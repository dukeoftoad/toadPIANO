                                                 

                                                           
                             
                                                               
                                                                
                                      
                                    
   

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from app.db.database import db_session

SKILLS = [
    ("skill_middle_c", "geography", "Locate Middle C (C4)", "Find Middle C quickly using the 2-black-key group without looking at labels.", "atomic"),
    ("skill_five_finger_c", "technique", "C 5-Finger Position (RH)", "Play C4-D4-E4-F4-G4 smoothly with fingers 1-2-3-4-5.", "atomic"),
    ("skill_quarter_pulse", "rhythm", "Steady Quarter-Note Pulse", "Maintain even beat spacing aligned to a 60-90 BPM metronome.", "atomic"),
    ("skill_c_major_scale", "technique", "C Major Scale (1 Octave RH)", "Execute the 1-2-3-1-2-3-4-5 thumb-under crossover smoothly from C4 to C5.", "composite"),
    ("skill_c_major_triad", "harmony", "C Major Triad & Broken Chord", "Play C4-E4-G4 simultaneously as a block chord and sequentially as an arpeggio.", "atomic"),
    ("skill_chord_inversions", "harmony", "Root & First Inversion Triads", "Transition smoothly between C Major root position (C-E-G) and first inversion (E-G-C).", "composite"),
    ("skill_two_hand_sync", "coordination", "Hands-Together Block Accompaniment", "Coordinate a simple right-hand melody with left-hand root bass notes.", "composite"),
    ("skill_phrase_control", "repertoire", "Simple Classical Phrase Execution", "Play a 4-bar public-domain melody with consistent note accuracy and steady tempo.", "composite"),
]

CONCEPTS = [
    ("concept_middle_c", "geography", "Middle C & Black-Key Landmarks", "The piano keyboard repeats groups of 2 and 3 black keys. C always sits immediately to the left of every 2-black-key group; Middle C is C4 (MIDI 60).", ["C4 = MIDI 60", "C3 = MIDI 48", "C5 = MIDI 72"], ["Confusing C with F (left of the 3-black-key group)"], ["beginner", "keyboard"]),
    ("concept_whole_half", "theory", "Half Steps & Whole Steps", "A half step (semitone) is the very next adjacent key (white or black). A whole step equals two half steps.", ["E to F is a half step", "C to D is a whole step"], ["Assuming every pair of adjacent white keys is a whole step"], ["theory", "intervals"]),
    ("concept_major_scale", "theory", "Major Scale Formula (W-W-H-W-W-W-H)", "Every major scale follows the interval pattern Whole-Whole-Half-Whole-Whole-Whole-Half. Starting on C uses only white keys.", ["C-D-E-F-G-A-B-C"], ["Forgetting the half steps between E-F and B-C"], ["scales", "theory"]),
    ("concept_quarter_pulse", "rhythm", "Quarter Note & BPM Pulse", "In 4/4 time, each quarter note receives 1 beat. At 60 BPM, each beat lasts 1,000 ms; at 80 BPM, 750 ms.", ["4 quarter notes per measure in 4/4"], ["Speeding up on easy notes and slowing down on transitions"], ["rhythm", "metronome"]),
    ("concept_triad", "harmony", "Major Triad Structure", "A major triad stacks a root, a major third (4 semitones), and a perfect fifth (7 semitones).", ["C Major: C (60) + E (64) + G (67)"], ["Collapsing fingers flat instead of striking evenly"], ["chords", "harmony"]),
    ("concept_inversions", "harmony", "Chord Inversions", "Rearranging the same triad notes so a different pitch is on the bottom creates smoother voice leading.", ["1st inversion C Major: E4-G4-C5"], ["Thinking an inversion is a completely different chord"], ["chords", "voice-leading"]),
]

RELATIONS = [
    ("prerequisite_of", "skill", "skill_middle_c", "skill", "skill_five_finger_c", 1.0, "Must locate C4 before 5-finger position"),
    ("prerequisite_of", "skill", "skill_five_finger_c", "skill", "skill_c_major_scale", 1.0, "5-finger control precedes thumb-under scale"),
    ("prerequisite_of", "skill", "skill_quarter_pulse", "skill", "skill_c_major_scale", 0.8, "Even pulse supports scale rhythm"),
    ("prerequisite_of", "skill", "skill_five_finger_c", "skill", "skill_c_major_triad", 0.9, "C-E-G sits inside C 5-finger position"),
    ("prerequisite_of", "skill", "skill_c_major_triad", "skill", "skill_chord_inversions", 1.0, "Root triad precedes inversions"),
    ("prerequisite_of", "skill", "skill_c_major_scale", "skill", "skill_phrase_control", 0.9, "Scale fluency supports melodic phrases"),
    ("prerequisite_of", "skill", "skill_c_major_triad", "skill", "skill_two_hand_sync", 0.9, "Triad familiarity helps left-hand harmony"),
    ("teaches", "concept", "concept_middle_c", "skill", "skill_middle_c", 1.0, "Landmark concept supports Middle C skill"),
    ("teaches", "concept", "concept_major_scale", "skill", "skill_c_major_scale", 1.0, "Scale formula explains C Major scale"),
    ("teaches", "concept", "concept_quarter_pulse", "skill", "skill_quarter_pulse", 1.0, "Pulse math explains metronome timing"),
    ("teaches", "concept", "concept_triad", "skill", "skill_c_major_triad", 1.0, "Triad intervals define C Major chord"),
    ("teaches", "concept", "concept_inversions", "skill", "skill_chord_inversions", 1.0, "Inversion theory supports smooth chord changes"),
]

STAGES = [
    ("stage_1", "STG-01", "Stage 1: Foundations & Keyboard Geography", "Orient on the keyboard, lock in Middle C, and build relaxed 5-finger control.", 1),
    ("stage_2", "STG-02", "Stage 2: Scales, Rhythm & Harmony Basics", "Develop steady metronome pulse, 1-octave C Major scale crossover, and core triads.", 2),
    ("stage_3", "STG-03", "Stage 3: Coordination & First Repertoire", "Combine hands on simple accompaniments and play real public-domain classical phrases.", 3),
]

MODULES = [
    ("mod_1_1", "stage_1", "MOD-1.1", "Keyboard Landmarks & Middle C", "Find any C instantly and place the right hand in C position.", 1, []),
    ("mod_1_2", "stage_1", "MOD-1.2", "Five-Finger Control & Pulse", "Play smooth stepwise patterns in C position with an even quarter-note beat.", 2, ["skill_middle_c"]),
    ("mod_2_1", "stage_2", "MOD-2.1", "C Major Scale & Thumb-Under", "Master the 1-2-3-1-2-3-4-5 fingering across one full octave.", 1, ["skill_five_finger_c", "skill_quarter_pulse"]),
    ("mod_2_2", "stage_2", "MOD-2.2", "Major Triads & Inversions", "Hear and feel C Major block chords, arpeggios, and first inversion.", 2, ["skill_five_finger_c"]),
    ("mod_3_1", "stage_3", "MOD-3.1", "Hands-Together Foundations", "Pair a right-hand melody with simple left-hand bass roots.", 1, ["skill_c_major_triad", "skill_quarter_pulse"]),
    ("mod_3_2", "stage_3", "MOD-3.2", "First Classical Repertoire", "Apply scales and pulse to recognizable public-domain phrases.", 2, ["skill_c_major_scale", "skill_phrase_control"]),
]

LESSONS = [
    ("les_1_1", "mod_1_1", "LES-1.1", "Finding Middle C (C4)", ["Locate 2-black-key groups", "Strike Middle C (MIDI 60) cleanly"], "# Finding Middle C\n\nLook for the group of **two black keys** near the center of your keyboard. The white key immediately to the left is **Middle C (C4, MIDI 60)**.\n\nRest your right thumb (finger 1) lightly on C4 and press down with a relaxed wrist.", ["skill_middle_c"], ["concept_middle_c"], 1),
    ("les_1_2", "mod_1_2", "LES-1.2", "Five-Finger C Position Walk", ["Keep fingers 1-5 curved on C-D-E-F-G", "Play evenly on every beat"], "# Five-Finger C Position\n\nPlace right-hand fingers **1-2-3-4-5** on **C4-D4-E4-F4-G4**. Walk up and back down in steady quarter notes without lifting your wrist.", ["skill_five_finger_c", "skill_quarter_pulse"], ["concept_whole_half", "concept_quarter_pulse"], 1),
    ("les_2_1", "mod_2_1", "LES-2.1", "C Major Scale Ascending", ["Execute the 3-to-1 thumb-under on F4", "Reach C5 with even timing"], "# C Major Scale (1 Octave)\n\nPlay **C4-D4-E4** with fingers 1-2-3, then pass your thumb smoothly under to **F4** and continue **G4-A4-B4-C5** with fingers 2-3-4-5.", ["skill_c_major_scale"], ["concept_major_scale"], 1),
    ("les_2_2", "mod_2_2", "LES-2.2", "C Major Triad: Block & Broken", ["Play C4-E4-G4 simultaneously", "Break the triad into an even arpeggio"], "# C Major Triad\n\nA **C Major triad** stacks C4 (root), E4 (major third), and G4 (perfect fifth). Practice landing all three keys together, then rolling them one by one.", ["skill_c_major_triad"], ["concept_triad"], 1),
    ("les_3_1", "mod_3_1", "LES-3.1", "Left-Hand Bass + Right-Hand Melody", ["Hold C3 bass under a C-E-G right-hand motif", "Keep both hands aligned on Beat 1"], "# First Hands-Together Sync\n\nStrike **C3 (MIDI 48)** in your left hand on Beat 1 while your right hand plays **C4-E4-G4-E4**. Focus on landing Beat 1 cleanly together.", ["skill_two_hand_sync"], ["concept_triad", "concept_quarter_pulse"], 1),
    ("les_3_2", "mod_3_2", "LES-3.2", "Ode to Joy — Opening Phrase", ["Play Beethoven's 8-note opening motif in C position", "Maintain steady quarter-note tempo"], "# Ode to Joy (Phrase 1)\n\nStarting on **E4** with finger 3 in C position, play: `E4 E4 F4 G4 | G4 F4 E4 D4`. Keep every note connected (legato) and steady.", ["skill_phrase_control", "skill_five_finger_c"], ["concept_quarter_pulse"], 1),
]

EXERCISES = [
    (
        "ex_middle_c_v1", "les_1_1", "EX-MIDDLE-C", "Middle C Anchor Drill", "note_drill", 1, 68, "4/4",
        [
            {"midi": 60, "beat": 0.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 60, "beat": 1.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 60, "beat": 2.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 60, "beat": 3.0, "duration_beats": 1.0, "hand": "right"},
        ],
        ["skill_middle_c", "skill_quarter_pulse"],
        "Play Middle C (C4) four times in a row, locked to the quarter-note beat.",
        {"timing_tolerance_ms": 200, "chord_window_ms": 90},
    ),
    (
        "ex_five_finger_v1", "les_1_2", "EX-5FINGER-C", "C 5-Finger Walk Up & Down", "note_drill", 1, 72, "4/4",
        [
            {"midi": 60, "beat": 0.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 62, "beat": 1.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 64, "beat": 2.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 65, "beat": 3.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 67, "beat": 4.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 65, "beat": 5.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 64, "beat": 6.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 62, "beat": 7.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 60, "beat": 8.0, "duration_beats": 1.0, "hand": "right"},
        ],
        ["skill_five_finger_c", "skill_quarter_pulse"],
        "Walk smoothly from C4 up to G4 and back to C4 using fingers 1-2-3-4-5-4-3-2-1.",
        {"timing_tolerance_ms": 180, "chord_window_ms": 90},
    ),
    (
        "ex_c_major_scale_v1", "les_2_1", "EX-C-MAJOR-SCALE", "C Major Scale Ascending (C4–C5)", "scale", 2, 76, "4/4",
        [
            {"midi": 60, "beat": 0.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 62, "beat": 1.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 64, "beat": 2.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 65, "beat": 3.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 67, "beat": 4.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 69, "beat": 5.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 71, "beat": 6.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 72, "beat": 7.0, "duration_beats": 1.0, "hand": "right"},
        ],
        ["skill_c_major_scale", "skill_quarter_pulse"],
        "Play C4 through C5 ascending with the 1-2-3-1-2-3-4-5 thumb-under fingering.",
        {"timing_tolerance_ms": 170, "chord_window_ms": 90},
    ),
    (
        "ex_c_triad_v1", "les_2_2", "EX-C-TRIAD", "C Major Block Chord & Arpeggio", "chord", 2, 72, "4/4",
        [
            {"midi": 60, "beat": 0.0, "duration_beats": 2.0, "hand": "right"},
            {"midi": 64, "beat": 0.0, "duration_beats": 2.0, "hand": "right"},
            {"midi": 67, "beat": 0.0, "duration_beats": 2.0, "hand": "right"},
            {"midi": 60, "beat": 2.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 64, "beat": 3.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 67, "beat": 4.0, "duration_beats": 1.0, "hand": "right"},
        ],
        ["skill_c_major_triad"],
        "Strike C4-E4-G4 together on Beat 1, then play C4, E4, G4 one note per beat.",
        {"timing_tolerance_ms": 180, "chord_window_ms": 100},
    ),
    (
        "ex_two_hand_sync_v1", "les_3_1", "EX-2HAND-SYNC", "Bass Root + C Triad Motif", "phrase", 3, 68, "4/4",
        [
            {"midi": 48, "beat": 0.0, "duration_beats": 4.0, "hand": "left"},
            {"midi": 60, "beat": 0.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 64, "beat": 1.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 67, "beat": 2.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 64, "beat": 3.0, "duration_beats": 1.0, "hand": "right"},
        ],
        ["skill_two_hand_sync", "skill_c_major_triad"],
        "Play C3 (left hand) and C4 (right hand) together on Beat 1, then continue E4-G4-E4 in the right hand.",
        {"timing_tolerance_ms": 190, "chord_window_ms": 110},
    ),
    (
        "ex_ode_to_joy_v1", "les_3_2", "EX-ODE-JOY-P1", "Ode to Joy — Phrase 1", "phrase", 3, 84, "4/4",
        [
            {"midi": 64, "beat": 0.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 64, "beat": 1.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 65, "beat": 2.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 67, "beat": 3.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 67, "beat": 4.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 65, "beat": 5.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 64, "beat": 6.0, "duration_beats": 1.0, "hand": "right"},
            {"midi": 62, "beat": 7.0, "duration_beats": 1.0, "hand": "right"},
        ],
        ["skill_phrase_control", "skill_five_finger_c"],
        "Play the opening 8 notes of Beethoven's Ode to Joy in steady quarter notes.",
        {"timing_tolerance_ms": 165, "chord_window_ms": 90},
    ),
]

PRACTICE_KITS = [
    ("kit_day1_warmup", "KIT-WARMUP-01", "5-Minute Beginner Warm-Up", "Anchor Middle C and loosen all five right-hand fingers before repertoire practice.", ["skill_middle_c", "skill_five_finger_c"], ["ex_middle_c_v1", "ex_five_finger_v1"], [60, 72, 84]),
    ("kit_c_major_fluency", "KIT-CMAJOR-01", "C Major Scale & Triad Ladder", "Build smooth thumb-under crossover and clean C Major chord landings across three tempos.", ["skill_c_major_scale", "skill_c_major_triad"], ["ex_c_major_scale_v1", "ex_c_triad_v1"], [64, 76, 88, 100]),
    ("kit_first_song", "KIT-REPERTOIRE-01", "Ode to Joy Phrase Builder", "Combine steady 5-finger control with left-hand sync to master your first classical phrase.", ["skill_two_hand_sync", "skill_phrase_control"], ["ex_two_hand_sync_v1", "ex_ode_to_joy_v1"], [66, 76, 84]),
]

REPERTOIRE = [
    ("rep_ode_to_joy", "REP-ODE-JOY", "Ode to Joy (Theme from Symphony No. 9)", "Ludwig van Beethoven", "Classical", 1, "C Major", 84, [{"name": "Phrase 1 (Bars 1-2)", "exercise_id": "ex_ode_to_joy_v1"}, {"name": "Phrase 2 (Bars 3-4)", "exercise_id": None}], ["skill_five_finger_c", "skill_quarter_pulse"], "assets/midi/ode_to_joy_c.mid", "Public Domain (Composed 1824)"),
    ("rep_minuet_g", "REP-MINUET-G", "Minuet in G Major, BWV Anh. 114 (Simplified)", "Christian Petzold", "Baroque", 3, "G Major", 96, [{"name": "Section A Opening (Bars 1-4)", "exercise_id": None}], ["skill_c_major_scale", "skill_two_hand_sync"], "assets/midi/minuet_g_intro.mid", "Public Domain (Notebook for Anna Magdalena Bach, 1725)"),
    ("rep_prelude_c", "REP-PRELUDE-C", "Prelude in C Major, BWV 846 (Opening Arpeggios)", "Johann Sebastian Bach", "Baroque", 4, "C Major", 72, [{"name": "Bars 1-4 Broken Chord Pattern", "exercise_id": "ex_c_triad_v1"}], ["skill_c_major_triad", "skill_chord_inversions", "skill_two_hand_sync"], "assets/midi/prelude_c_bwv846.mid", "Public Domain (The Well-Tempered Clavier, 1722)"),
]


def seed_initial_content(db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        for s in SKILLS:
            conn.execute(
                "INSERT OR IGNORE INTO skills (id, domain, title, description, granularity) VALUES (?, ?, ?, ?, ?)",
                s,
            )
        for c in CONCEPTS:
            conn.execute(
                """INSERT OR IGNORE INTO knowledge_concepts
                   (id, domain, title, definition, examples_json, misconceptions_json, tags_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (c[0], c[1], c[2], c[3], json.dumps(c[4]), json.dumps(c[5]), json.dumps(c[6])),
            )
        for r in RELATIONS:
            conn.execute(
                """INSERT OR IGNORE INTO knowledge_relations
                   (relation_type, source_type, source_id, target_type, target_id, strength, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                r,
            )
        for st in STAGES:
            conn.execute(
                "INSERT OR IGNORE INTO stages (id, code, title, description, order_index) VALUES (?, ?, ?, ?, ?)",
                st,
            )
        for m in MODULES:
            conn.execute(
                """INSERT OR IGNORE INTO modules
                   (id, stage_id, code, title, description, order_index, prerequisite_skill_ids_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (m[0], m[1], m[2], m[3], m[4], m[5], json.dumps(m[6])),
            )
        for les in LESSONS:
            conn.execute(
                """INSERT OR IGNORE INTO lessons
                   (id, module_id, code, title, objectives_json, content_markdown, skill_ids_json, concept_ids_json, order_index)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (les[0], les[1], les[2], les[3], json.dumps(les[4]), les[5], json.dumps(les[6]), json.dumps(les[7]), les[8]),
            )
        for ex in EXERCISES:
            conn.execute(
                """INSERT OR IGNORE INTO exercises
                   (id, lesson_id, code, title, exercise_type, difficulty, tempo_bpm, time_signature,
                    target_notes_json, skill_ids_json, instructions, scoring_rules_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    ex[0], ex[1], ex[2], ex[3], ex[4], ex[5], ex[6], ex[7],
                    json.dumps(ex[8]), json.dumps(ex[9]), ex[10], json.dumps(ex[11]),
                ),
            )
        for kit in PRACTICE_KITS:
            conn.execute(
                """INSERT OR IGNORE INTO practice_kits
                   (id, code, title, description, target_skill_ids_json, exercise_ids_json, tempo_ladder_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (kit[0], kit[1], kit[2], kit[3], json.dumps(kit[4]), json.dumps(kit[5]), json.dumps(kit[6])),
            )
        for rep in REPERTOIRE:
            conn.execute(
                """INSERT OR IGNORE INTO repertoire_items
                   (id, code, title, composer, style, difficulty, key_signature, tempo_bpm,
                    sections_json, prerequisite_skill_ids_json, midi_asset_ref, licensing_notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    rep[0], rep[1], rep[2], rep[3], rep[4], rep[5], rep[6], rep[7],
                    json.dumps(rep[8]), json.dumps(rep[9]), rep[10], rep[11],
                ),
            )
