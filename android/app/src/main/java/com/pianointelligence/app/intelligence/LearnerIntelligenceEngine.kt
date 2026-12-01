package com.pianointelligence.app.intelligence

import com.pianointelligence.app.content.Exercise
import com.pianointelligence.app.content.SeedContentRepository
import com.pianointelligence.app.scoring.ExerciseScoreResult
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

data class SkillMasteryState(
    val skillId: String,
    val title: String,
    val domain: String,
    val mastery: Double = 0.15,
    val uncertainty: Double = 0.85,
    val evidenceCount: Int = 0,
    val overrideNote: String? = null
)

data class AdaptiveRecommendation(
    val exercise: Exercise,
    val actionType: String,
    val rationale: String
)

   
                                                                                           
   
object LearnerIntelligenceEngine {
    fun initialSkillStates(): Map<String, SkillMasteryState> {
        return SeedContentRepository.skills.associate { skill ->
            skill.id to SkillMasteryState(
                skillId = skill.id,
                title = skill.title,
                domain = skill.domain
            )
        }
    }

    fun applyEvidence(
        current: Map<String, SkillMasteryState>,
        exercise: Exercise,
        score: ExerciseScoreResult
    ): Map<String, SkillMasteryState> {
        val updated = current.toMutableMap()
        val obs = score.combinedScore
        for (sid in exercise.skillIds) {
            val prev = updated[sid] ?: continue
            val alpha = (0.25 + 0.45 * prev.uncertainty * score.confidence).coerceIn(0.18, 0.75)
            val newMastery = ((1.0 - alpha) * prev.mastery + alpha * obs).coerceIn(0.0, 1.0)
            val newUnc = max(0.10, prev.uncertainty * (1.0 - 0.22 * score.confidence))
            updated[sid] = prev.copy(
                mastery = newMastery,
                uncertainty = newUnc,
                evidenceCount = prev.evidenceCount + 1
            )
        }
        return updated
    }

    fun applyLearnerCorrection(
        current: Map<String, SkillMasteryState>,
        skillId: String,
        newMastery: Double,
        note: String
    ): Map<String, SkillMasteryState> {
        val updated = current.toMutableMap()
        val prev = updated[skillId] ?: return current
        updated[skillId] = prev.copy(
            mastery = newMastery.coerceIn(0.0, 1.0),
            uncertainty = min(prev.uncertainty, 0.45),
            overrideNote = note
        )
        return updated
    }

    fun recommendNext(states: Map<String, SkillMasteryState>): AdaptiveRecommendation {
        val readySkill = SeedContentRepository.skills.firstOrNull { skill ->
            val st = states[skill.id] ?: return@firstOrNull false
            val prereqsMet = skill.prerequisites.all { (states[it]?.mastery ?: 0.0) >= 0.70 }
            prereqsMet && st.mastery < 0.85
        }
        val targetExercise = if (readySkill != null) {
            SeedContentRepository.exercises.firstOrNull { readySkill.id in it.skillIds }
                ?: SeedContentRepository.exercises.first()
        } else {
            SeedContentRepository.exercises.last()
        }
        val st = readySkill?.let { states[it.id] }
        val action = if (st != null && st.evidenceCount == 0) "Assess" else "Practice"
        val rationale = if (readySkill != null && st != null) {
            "'${readySkill.title}' has prerequisites met with ${(st.mastery * 100).roundToInt()}% mastery (±${(st.uncertainty * 100).roundToInt()}% uncertainty). '${targetExercise.title}' builds direct MIDI evidence."
        } else {
            "All core skills are strong—transfer your control into '${targetExercise.title}'."
        }
        return AdaptiveRecommendation(targetExercise, action, rationale)
    }

    fun answerTutorQuestion(question: String, states: Map<String, SkillMasteryState>): String {
        val q = question.lowercase()
        val rec = recommendNext(states)
        return when {
            "scale" in q || "thumb" in q ->
                "Use right-hand fingering 1-2-3-1-2-3-4-5 for C Major (C4–C5). Tuck your thumb smoothly under finger 3 on E4 before landing on F4. Recommended drill: ${rec.exercise.title}."
            "chord" in q || "triad" in q ->
                "A C Major triad combines C4 (60), E4 (64), and G4 (67). Keep fingers curved and drop into all three keys with balanced weight. Next step: ${rec.rationale}"
            "midi" in q || "connect" in q ->
                "Plug in your piano via USB-C OTG or pair BLE MIDI—Android MidiManager auto-connects on the Piano tab. You can also test any exercise offline using the touch keyboard."
            else ->
                "Based on your live skill map, your highest-value next step is '${rec.exercise.title}': ${rec.rationale}"
        }
    }
}
