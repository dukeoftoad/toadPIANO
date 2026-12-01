package com.pianointelligence.app

import com.pianointelligence.app.content.SeedContentRepository
import com.pianointelligence.app.content.TargetNote
import com.pianointelligence.app.intelligence.LearnerIntelligenceEngine
import com.pianointelligence.app.midi.MidiNoteEvent
import com.pianointelligence.app.scoring.ExerciseScoringEngine
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ExerciseScoringAndIntelligenceTest {

    @Test
    fun perfectMiddleCRunScores100Percent() {
        val targets = listOf(
            TargetNote(60, 0.0),
            TargetNote(60, 1.0),
            TargetNote(60, 2.0),
            TargetNote(60, 3.0)
        )
        val events = listOf(
            MidiNoteEvent(1000L, 60, 90, 0, true),
            MidiNoteEvent(2000L, 60, 88, 0, true),
            MidiNoteEvent(3010L, 60, 85, 0, true),
            MidiNoteEvent(3995L, 60, 92, 0, true)
        )
        val result = ExerciseScoringEngine.score(targets, events, tempoBpm = 60)
        assertEquals(1.0, result.noteAccuracy, 0.001)
        assertEquals(1.0, result.timingAccuracy, 0.001)
        assertTrue(result.missedNotes.isEmpty())
        assertTrue(result.extraNotes.isEmpty())
    }

    @Test
    fun evidenceUpdatesMasteryAndRecommendsNextExercise() {
        val initial = LearnerIntelligenceEngine.initialSkillStates()
        val ex = SeedContentRepository.exercises.first()
        val perfectScore = ExerciseScoringEngine.score(
            ex.targetNotes,
            listOf(
                MidiNoteEvent(1000L, 60, 90, 0, true),
                MidiNoteEvent(2000L, 60, 90, 0, true),
                MidiNoteEvent(3000L, 60, 90, 0, true),
                MidiNoteEvent(4000L, 60, 90, 0, true)
            ),
            tempoBpm = 60
        )
        val updated = LearnerIntelligenceEngine.applyEvidence(initial, ex, perfectScore)
        val middleC = updated["skill_middle_c"]!!
        assertTrue(middleC.mastery > 0.45)
        assertTrue(middleC.uncertainty < 0.85)

        val rec = LearnerIntelligenceEngine.recommendNext(updated)
        assertTrue(rec.rationale.isNotBlank())
    }
}
