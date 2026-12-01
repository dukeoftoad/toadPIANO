package com.pianointelligence.app.content

data class TargetNote(
    val midi: Int,
    val beat: Double,
    val durationBeats: Double = 1.0,
    val hand: String = "right"
)

data class Exercise(
    val id: String,
    val code: String,
    val title: String,
    val stageTitle: String,
    val exerciseType: String,
    val difficulty: Int,
    val tempoBpm: Int,
    val instructions: String,
    val skillIds: List<String>,
    val targetNotes: List<TargetNote>,
    val version: String = "1.0.0",
    val status: String = "published"
)

data class SkillNode(
    val id: String,
    val domain: String,
    val title: String,
    val prerequisites: List<String>
)

data class PracticeKit(
    val id: String,
    val title: String,
    val description: String,
    val exerciseIds: List<String>,
    val tempoLadder: List<Int>
)

data class RepertoireItem(
    val id: String,
    val title: String,
    val composer: String,
    val style: String,
    val keySignature: String,
    val difficulty: Int,
    val licensing: String,
    val linkedExerciseId: String?
)

data class CreativePrompt(
    val keyName: String,
    val chordSymbols: List<String>,
    val scaleMidi: List<Int>,
    val instruction: String
)

   
                                                                                                   
   
object SeedContentRepository {
    val skills: List<SkillNode> = listOf(
        SkillNode("skill_middle_c", "Geography", "Locate Middle C (C4)", emptyList()),
        SkillNode("skill_five_finger_c", "Technique", "C 5-Finger Position (RH)", listOf("skill_middle_c")),
        SkillNode("skill_quarter_pulse", "Rhythm", "Steady Quarter-Note Pulse", emptyList()),
        SkillNode("skill_c_major_scale", "Technique", "C Major Scale (1 Octave)", listOf("skill_five_finger_c", "skill_quarter_pulse")),
        SkillNode("skill_c_major_triad", "Harmony", "C Major Triad & Arpeggio", listOf("skill_five_finger_c")),
        SkillNode("skill_two_hand_sync", "Coordination", "Hands-Together Bass + Melody", listOf("skill_c_major_triad")),
        SkillNode("skill_phrase_control", "Repertoire", "Simple Classical Phrase", listOf("skill_c_major_scale"))
    )

    val exercises: List<Exercise> = listOf(
        Exercise(
            id = "ex_middle_c_v1",
            code = "EX-MIDDLE-C",
            title = "Middle C Anchor Drill",
            stageTitle = "Stage 1: Foundations",
            exerciseType = "note_drill",
            difficulty = 1,
            tempoBpm = 68,
            instructions = "Play Middle C (C4) four times in a row locked to the beat.",
            skillIds = listOf("skill_middle_c", "skill_quarter_pulse"),
            targetNotes = listOf(
                TargetNote(60, 0.0), TargetNote(60, 1.0), TargetNote(60, 2.0), TargetNote(60, 3.0)
            )
        ),
        Exercise(
            id = "ex_five_finger_v1",
            code = "EX-5FINGER-C",
            title = "C 5-Finger Walk Up & Down",
            stageTitle = "Stage 1: Foundations",
            exerciseType = "note_drill",
            difficulty = 1,
            tempoBpm = 72,
            instructions = "Walk smoothly from C4 up to G4 and back down using fingers 1-2-3-4-5-4-3-2-1.",
            skillIds = listOf("skill_five_finger_c", "skill_quarter_pulse"),
            targetNotes = listOf(
                TargetNote(60, 0.0), TargetNote(62, 1.0), TargetNote(64, 2.0), TargetNote(65, 3.0),
                TargetNote(67, 4.0), TargetNote(65, 5.0), TargetNote(64, 6.0), TargetNote(62, 7.0), TargetNote(60, 8.0)
            )
        ),
        Exercise(
            id = "ex_c_major_scale_v1",
            code = "EX-C-MAJOR-SCALE",
            title = "C Major Scale Ascending (C4–C5)",
            stageTitle = "Stage 2: Scales & Harmony",
            exerciseType = "scale",
            difficulty = 2,
            tempoBpm = 76,
            instructions = "Play C4 to C5 with 1-2-3-1-2-3-4-5 thumb-under fingering.",
            skillIds = listOf("skill_c_major_scale", "skill_quarter_pulse"),
            targetNotes = listOf(
                TargetNote(60, 0.0), TargetNote(62, 1.0), TargetNote(64, 2.0), TargetNote(65, 3.0),
                TargetNote(67, 4.0), TargetNote(69, 5.0), TargetNote(71, 6.0), TargetNote(72, 7.0)
            )
        ),
        Exercise(
            id = "ex_c_triad_v1",
            code = "EX-C-TRIAD",
            title = "C Major Block Chord & Arpeggio",
            stageTitle = "Stage 2: Scales & Harmony",
            exerciseType = "chord",
            difficulty = 2,
            tempoBpm = 72,
            instructions = "Strike C4-E4-G4 together on Beat 1, then play C4, E4, G4 sequentially.",
            skillIds = listOf("skill_c_major_triad"),
            targetNotes = listOf(
                TargetNote(60, 0.0, 2.0), TargetNote(64, 0.0, 2.0), TargetNote(67, 0.0, 2.0),
                TargetNote(60, 2.0), TargetNote(64, 3.0), TargetNote(67, 4.0)
            )
        ),
        Exercise(
            id = "ex_two_hand_sync_v1",
            code = "EX-2HAND-SYNC",
            title = "Bass Root + C Triad Motif",
            stageTitle = "Stage 3: Coordination & Repertoire",
            exerciseType = "phrase",
            difficulty = 3,
            tempoBpm = 68,
            instructions = "Play C3 (LH) and C4 (RH) together on Beat 1, then continue E4-G4-E4.",
            skillIds = listOf("skill_two_hand_sync", "skill_c_major_triad"),
            targetNotes = listOf(
                TargetNote(48, 0.0, 4.0, "left"), TargetNote(60, 0.0),
                TargetNote(64, 1.0), TargetNote(67, 2.0), TargetNote(64, 3.0)
            )
        ),
        Exercise(
            id = "ex_ode_to_joy_v1",
            code = "EX-ODE-JOY-P1",
            title = "Ode to Joy — Phrase 1",
            stageTitle = "Stage 3: Coordination & Repertoire",
            exerciseType = "phrase",
            difficulty = 3,
            tempoBpm = 84,
            instructions = "Play Beethoven's 8-note opening theme in steady quarter notes.",
            skillIds = listOf("skill_phrase_control", "skill_five_finger_c"),
            targetNotes = listOf(
                TargetNote(64, 0.0), TargetNote(64, 1.0), TargetNote(65, 2.0), TargetNote(67, 3.0),
                TargetNote(67, 4.0), TargetNote(65, 5.0), TargetNote(64, 6.0), TargetNote(62, 7.0)
            )
        )
    )

    val practiceKits: List<PracticeKit> = listOf(
        PracticeKit("kit_warmup", "5-Minute Beginner Warm-Up", "Middle C anchor + 5-finger dexterity.", listOf("ex_middle_c_v1", "ex_five_finger_v1"), listOf(60, 72, 84)),
        PracticeKit("kit_cmajor", "C Major Scale & Triad Ladder", "Build smooth thumb-under crossover and clean triads.", listOf("ex_c_major_scale_v1", "ex_c_triad_v1"), listOf(64, 76, 88, 100)),
        PracticeKit("kit_ode", "Ode to Joy Phrase Builder", "Hands-together pulse leading into Beethoven's theme.", listOf("ex_two_hand_sync_v1", "ex_ode_to_joy_v1"), listOf(66, 76, 84))
    )

    val repertoire: List<RepertoireItem> = listOf(
        RepertoireItem("rep_ode", "Ode to Joy (Theme)", "Ludwig van Beethoven", "Classical", "C Major", 1, "Public Domain (1824)", "ex_ode_to_joy_v1"),
        RepertoireItem("rep_minuet", "Minuet in G Major (Simplified)", "Christian Petzold", "Baroque", "G Major", 3, "Public Domain (1725)", null),
        RepertoireItem("rep_prelude", "Prelude in C Major, BWV 846", "Johann Sebastian Bach", "Baroque", "C Major", 4, "Public Domain (1722)", "ex_c_triad_v1")
    )

    val creativePrompts: List<CreativePrompt> = listOf(
        CreativePrompt("C Major", listOf("C", "Am", "F", "G"), listOf(60, 62, 64, 65, 67, 69, 71, 72), "Improvise a 4-bar right-hand melody over C–Am–F–G using only white keys."),
        CreativePrompt("A Minor", listOf("Am", "F", "C", "G"), listOf(57, 59, 60, 62, 64, 65, 67, 69), "Create a call-and-response phrase ending bar 2 on E4 and bar 4 on A4."),
        CreativePrompt("G Major", listOf("G", "Em", "C", "D"), listOf(55, 57, 59, 60, 62, 64, 66, 67), "Highlight F# (MIDI 66) resolving upward to G4 over the I–vi–IV–V loop.")
    )
}
