-- Piano Learning Intelligence — Complete Operational, Intelligence & Evolution Schema (Phases 1–11)
-- SQLite (WAL mode, foreign keys enabled)

PRAGMA foreign_keys = ON;

-- =====================================================================
-- PHASE 1: Learners & Core Operational Entities
-- =====================================================================
CREATE TABLE IF NOT EXISTS learners (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    goals_json TEXT NOT NULL DEFAULT '[]',
    preferences_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- =====================================================================
-- PHASE 3: Concept/Skill Graph & Versioned Content Foundation
-- =====================================================================
CREATE TABLE IF NOT EXISTS skills (
    id TEXT PRIMARY KEY,
    domain TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    granularity TEXT NOT NULL DEFAULT 'atomic',
    rubric_json TEXT NOT NULL DEFAULT '{}',
    version TEXT NOT NULL DEFAULT '1.0.0',
    status TEXT NOT NULL DEFAULT 'published'
);

CREATE TABLE IF NOT EXISTS knowledge_concepts (
    id TEXT PRIMARY KEY,
    domain TEXT NOT NULL,
    title TEXT NOT NULL,
    definition TEXT NOT NULL,
    examples_json TEXT NOT NULL DEFAULT '[]',
    misconceptions_json TEXT NOT NULL DEFAULT '[]',
    tags_json TEXT NOT NULL DEFAULT '[]',
    version TEXT NOT NULL DEFAULT '1.0.0',
    status TEXT NOT NULL DEFAULT 'published'
);

CREATE TABLE IF NOT EXISTS knowledge_relations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    relation_type TEXT NOT NULL, -- prerequisite_of | teaches | applies | related_to
    source_type TEXT NOT NULL,   -- skill | concept | lesson | exercise | repertoire
    source_id TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    strength REAL NOT NULL DEFAULT 1.0,
    notes TEXT NOT NULL DEFAULT '',
    provenance TEXT NOT NULL DEFAULT 'seed_v1',
    UNIQUE(relation_type, source_type, source_id, target_type, target_id)
);

CREATE TABLE IF NOT EXISTS stages (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    order_index INTEGER NOT NULL,
    version TEXT NOT NULL DEFAULT '1.0.0',
    status TEXT NOT NULL DEFAULT 'published'
);

CREATE TABLE IF NOT EXISTS modules (
    id TEXT PRIMARY KEY,
    stage_id TEXT NOT NULL REFERENCES stages(id) ON DELETE CASCADE,
    code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    order_index INTEGER NOT NULL,
    prerequisite_skill_ids_json TEXT NOT NULL DEFAULT '[]',
    version TEXT NOT NULL DEFAULT '1.0.0',
    status TEXT NOT NULL DEFAULT 'published'
);

CREATE TABLE IF NOT EXISTS lessons (
    id TEXT PRIMARY KEY,
    module_id TEXT NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    objectives_json TEXT NOT NULL DEFAULT '[]',
    content_markdown TEXT NOT NULL,
    skill_ids_json TEXT NOT NULL DEFAULT '[]',
    concept_ids_json TEXT NOT NULL DEFAULT '[]',
    order_index INTEGER NOT NULL,
    version TEXT NOT NULL DEFAULT '1.0.0',
    status TEXT NOT NULL DEFAULT 'published',
    UNIQUE(code, version)
);

CREATE TABLE IF NOT EXISTS exercises (
    id TEXT PRIMARY KEY,
    lesson_id TEXT REFERENCES lessons(id) ON DELETE SET NULL,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    exercise_type TEXT NOT NULL, -- note_drill | scale | rhythm | chord | phrase | diagnostic
    difficulty INTEGER NOT NULL DEFAULT 1,
    tempo_bpm INTEGER NOT NULL DEFAULT 72,
    time_signature TEXT NOT NULL DEFAULT '4/4',
    target_notes_json TEXT NOT NULL,
    skill_ids_json TEXT NOT NULL DEFAULT '[]',
    instructions TEXT NOT NULL,
    scoring_rules_json TEXT NOT NULL DEFAULT '{}',
    version TEXT NOT NULL DEFAULT '1.0.0',
    status TEXT NOT NULL DEFAULT 'published',
    UNIQUE(code, version)
);

CREATE TABLE IF NOT EXISTS practice_kits (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    target_skill_ids_json TEXT NOT NULL DEFAULT '[]',
    exercise_ids_json TEXT NOT NULL DEFAULT '[]',
    tempo_ladder_json TEXT NOT NULL DEFAULT '[60, 72, 84]',
    version TEXT NOT NULL DEFAULT '1.0.0',
    status TEXT NOT NULL DEFAULT 'published',
    UNIQUE(code, version)
);

CREATE TABLE IF NOT EXISTS repertoire_items (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    composer TEXT NOT NULL,
    style TEXT NOT NULL,
    difficulty INTEGER NOT NULL DEFAULT 1,
    key_signature TEXT NOT NULL DEFAULT 'C Major',
    tempo_bpm INTEGER NOT NULL DEFAULT 80,
    sections_json TEXT NOT NULL DEFAULT '[]',
    prerequisite_skill_ids_json TEXT NOT NULL DEFAULT '[]',
    midi_asset_ref TEXT NOT NULL DEFAULT '',
    licensing_notes TEXT NOT NULL DEFAULT 'Public Domain',
    version TEXT NOT NULL DEFAULT '1.0.0',
    status TEXT NOT NULL DEFAULT 'published',
    UNIQUE(code, version)
);

-- =====================================================================
-- PHASE 2: Practice Sessions, MIDI Events, Performance Analysis & Evidence
-- =====================================================================
CREATE TABLE IF NOT EXISTS practice_sessions (
    id TEXT PRIMARY KEY,
    learner_id TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
    exercise_id TEXT NOT NULL REFERENCES exercises(id),
    started_at TEXT NOT NULL,
    completed_at TEXT,
    source_device TEXT NOT NULL DEFAULT 'virtual_keyboard',
    tempo_bpm INTEGER NOT NULL DEFAULT 72,
    status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE IF NOT EXISTS midi_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES practice_sessions(id) ON DELETE CASCADE,
    timestamp_ms INTEGER NOT NULL,
    status_byte INTEGER NOT NULL,
    note_midi INTEGER NOT NULL,
    velocity INTEGER NOT NULL,
    channel INTEGER NOT NULL DEFAULT 0,
    event_type TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_midi_events_session_ts
    ON midi_events(session_id, timestamp_ms);

CREATE TABLE IF NOT EXISTS performance_analyses (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL UNIQUE REFERENCES practice_sessions(id) ON DELETE CASCADE,
    exercise_id TEXT NOT NULL REFERENCES exercises(id),
    analysis_version TEXT NOT NULL DEFAULT 'det-v1.0',
    note_accuracy REAL NOT NULL,
    timing_accuracy REAL NOT NULL,
    avg_timing_offset_ms REAL NOT NULL,
    missed_notes_json TEXT NOT NULL DEFAULT '[]',
    extra_notes_json TEXT NOT NULL DEFAULT '[]',
    aligned_notes_json TEXT NOT NULL DEFAULT '[]',
    summary_feedback TEXT NOT NULL,
    confidence REAL NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence_records (
    id TEXT PRIMARY KEY,
    learner_id TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
    session_id TEXT REFERENCES practice_sessions(id) ON DELETE SET NULL,
    skill_id TEXT NOT NULL REFERENCES skills(id),
    source_type TEXT NOT NULL DEFAULT 'midi_exercise',
    observed_outcome TEXT NOT NULL,
    score REAL NOT NULL,
    confidence REAL NOT NULL,
    context_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_evidence_learner_skill
    ON evidence_records(learner_id, skill_id, created_at);

-- =====================================================================
-- PHASE 4: Learner Intelligence Model (Skill States, Memory, Corrections)
-- =====================================================================
CREATE TABLE IF NOT EXISTS learner_skill_states (
    learner_id TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
    skill_id TEXT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    mastery_estimate REAL NOT NULL DEFAULT 0.15,
    uncertainty REAL NOT NULL DEFAULT 0.85,
    evidence_count INTEGER NOT NULL DEFAULT 0,
    stability_days REAL NOT NULL DEFAULT 3.0,
    next_review_at TEXT,
    last_observed_at TEXT,
    learner_override_note TEXT,
    provenance TEXT NOT NULL DEFAULT 'prior',
    PRIMARY KEY (learner_id, skill_id)
);

CREATE TABLE IF NOT EXISTS learner_memories (
    id TEXT PRIMARY KEY,
    learner_id TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
    memory_type TEXT NOT NULL, -- episodic | semantic | preference | hypothesis
    content TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.8,
    provenance TEXT NOT NULL DEFAULT 'user_stated',
    editable INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- =====================================================================
-- PHASE 6: Adaptive Recommendations & Outcomes
-- =====================================================================
CREATE TABLE IF NOT EXISTS recommendations (
    id TEXT PRIMARY KEY,
    learner_id TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
    action_type TEXT NOT NULL, -- teach | practice | review | assess | repertoire | create
    target_type TEXT NOT NULL, -- exercise | lesson | practice_kit | repertoire
    target_id TEXT NOT NULL,
    rationale TEXT NOT NULL,
    alternatives_json TEXT NOT NULL DEFAULT '[]',
    learner_response TEXT NOT NULL DEFAULT 'pending', -- pending | accepted | skipped | deferred
    outcome_score REAL,
    created_at TEXT NOT NULL,
    responded_at TEXT
);

-- =====================================================================
-- PHASE 7 & 8: AI Agent Audit Runs & Generated Content Lifecycle
-- =====================================================================
CREATE TABLE IF NOT EXISTS agent_runs (
    id TEXT PRIMARY KEY,
    learner_id TEXT REFERENCES learners(id) ON DELETE SET NULL,
    role TEXT NOT NULL, -- tutor | learner_analyst | planner | practice_coach | critic_validator | research
    task_summary TEXT NOT NULL,
    model_route TEXT NOT NULL, -- deterministic | local_rules | external_llm
    tool_calls_json TEXT NOT NULL DEFAULT '[]',
    output_json TEXT NOT NULL DEFAULT '{}',
    latency_ms INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'completed',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS generated_content_artifacts (
    id TEXT PRIMARY KEY,
    artifact_type TEXT NOT NULL, -- lesson | exercise | practice_kit | bridge_lesson
    target_skill_id TEXT REFERENCES skills(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    draft_payload_json TEXT NOT NULL,
    validation_report_json TEXT NOT NULL DEFAULT '{}',
    lifecycle_state TEXT NOT NULL DEFAULT 'proposed', -- proposed | checked | experimental | established | revised | retired
    version TEXT NOT NULL DEFAULT '0.1.0-exp',
    provenance TEXT NOT NULL DEFAULT 'content_creator_v1',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- =====================================================================
-- PHASE 9 & 10: Research Catalog, Gap Queue, Experiments & Co-Evolution
-- =====================================================================
CREATE TABLE IF NOT EXISTS research_resources (
    id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    source_url TEXT NOT NULL,
    license TEXT NOT NULL DEFAULT 'Unknown',
    capabilities TEXT NOT NULL,
    evaluation_notes TEXT NOT NULL DEFAULT '',
    decision TEXT NOT NULL DEFAULT 'evaluating', -- adopt | defer | reject | evaluating
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS gap_queue (
    id TEXT PRIMARY KEY,
    learner_id TEXT REFERENCES learners(id) ON DELETE CASCADE,
    gap_type TEXT NOT NULL, -- knowledge | execution | coordination | retention | curriculum_bridge | capability
    skill_id TEXT REFERENCES skills(id) ON DELETE SET NULL,
    description TEXT NOT NULL,
    evidence_summary TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open', -- open | researching | bridged | resolved | dismissed
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS experiments (
    id TEXT PRIMARY KEY,
    hypothesis TEXT NOT NULL,
    strategy_name TEXT NOT NULL,
    baseline_config_json TEXT NOT NULL DEFAULT '{}',
    variant_config_json TEXT NOT NULL DEFAULT '{}',
    metric_name TEXT NOT NULL DEFAULT 'combined_score',
    baseline_value REAL,
    variant_value REAL,
    status TEXT NOT NULL DEFAULT 'running', -- running | evaluated | promoted | rolled_back
    decision_notes TEXT NOT NULL DEFAULT '',
    rollback_version TEXT NOT NULL DEFAULT 'baseline_v1',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS teaching_interventions (
    id TEXT PRIMARY KEY,
    learner_id TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
    skill_id TEXT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    teaching_method TEXT NOT NULL, -- visual_keyboard | metronome_ladder | chunked_phrase | concept_first | chord_block
    context_json TEXT NOT NULL DEFAULT '{}',
    immediate_score REAL NOT NULL,
    retention_score REAL,
    transfer_score REAL,
    learner_feedback TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS system_capabilities (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    phase INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'active', -- active | experimental | planned | rolled_back
    version TEXT NOT NULL DEFAULT '1.0.0',
    notes TEXT NOT NULL DEFAULT ''
);
