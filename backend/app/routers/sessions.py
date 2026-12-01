from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.db.database import db_session
from app.models.schemas import (
    LearnerCreate,
    LearnerOut,
    MidiEventsBatchIn,
    PerformanceAnalysisOut,
    SessionCreate,
    SessionOut,
)
from app.modules.learner_model import update_skill_state_from_evidence
from app.modules.midi_scoring import score_midi_performance

router = APIRouter(prefix="/api/v1", tags=["Phase 1-2: Learners, Sessions & MIDI Core"])


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.post("/learners", response_model=LearnerOut, status_code=201)
def create_learner(payload: LearnerCreate) -> LearnerOut:
    learner_id = f"lrn_{uuid.uuid4().hex[:12]}"
    now = _utc_now()
    with db_session() as conn:
        conn.execute(
            """INSERT INTO learners (id, display_name, goals_json, preferences_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (learner_id, payload.display_name, json.dumps(payload.goals), json.dumps(payload.preferences), now, now),
        )
    return LearnerOut(
        id=learner_id,
        display_name=payload.display_name,
        goals=payload.goals,
        preferences=payload.preferences,
        created_at=now,
        updated_at=now,
    )


@router.get("/learners/{learner_id}", response_model=LearnerOut)
def get_learner(learner_id: str) -> LearnerOut:
    with db_session() as conn:
        row = conn.execute("SELECT * FROM learners WHERE id = ?", (learner_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Learner not found")
    return LearnerOut(
        id=row["id"],
        display_name=row["display_name"],
        goals=json.loads(row["goals_json"]),
        preferences=json.loads(row["preferences_json"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.post("/sessions", response_model=SessionOut, status_code=201)
def start_session(payload: SessionCreate) -> SessionOut:
    session_id = f"ses_{uuid.uuid4().hex[:12]}"
    now = _utc_now()
    with db_session() as conn:
        learner = conn.execute("SELECT id FROM learners WHERE id = ?", (payload.learner_id,)).fetchone()
        if not learner:
            raise HTTPException(status_code=404, detail="Learner not found")
        exercise = conn.execute("SELECT id FROM exercises WHERE id = ?", (payload.exercise_id,)).fetchone()
        if not exercise:
            raise HTTPException(status_code=404, detail="Exercise not found")
        conn.execute(
            """INSERT INTO practice_sessions
               (id, learner_id, exercise_id, started_at, source_device, tempo_bpm, status)
               VALUES (?, ?, ?, ?, ?, ?, 'active')""",
            (session_id, payload.learner_id, payload.exercise_id, now, payload.source_device, payload.tempo_bpm),
        )
    return SessionOut(
        id=session_id,
        learner_id=payload.learner_id,
        exercise_id=payload.exercise_id,
        started_at=now,
        completed_at=None,
        source_device=payload.source_device,
        tempo_bpm=payload.tempo_bpm,
        status="active",
    )


@router.post("/sessions/{session_id}/events")
def ingest_midi_events(session_id: str, payload: MidiEventsBatchIn) -> dict[str, int | str]:
    with db_session() as conn:
        session = conn.execute("SELECT id FROM practice_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session:
            raise HTTPException(status_code=404, detail="Practice session not found")
        conn.executemany(
            """INSERT INTO midi_events
               (session_id, timestamp_ms, status_byte, note_midi, velocity, channel, event_type)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [
                (session_id, e.timestamp_ms, e.status_byte, e.note_midi, e.velocity, e.channel, e.event_type)
                for e in payload.events
            ],
        )
    return {"session_id": session_id, "ingested_count": len(payload.events)}


@router.post("/sessions/{session_id}/complete", response_model=PerformanceAnalysisOut)
def complete_and_score_session(session_id: str) -> PerformanceAnalysisOut:
    now = _utc_now()
    with db_session() as conn:
        session = conn.execute("SELECT * FROM practice_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session:
            raise HTTPException(status_code=404, detail="Practice session not found")

        exercise = conn.execute("SELECT * FROM exercises WHERE id = ?", (session["exercise_id"],)).fetchone()
        if not exercise:
            raise HTTPException(status_code=404, detail="Exercise not found")

        event_rows = conn.execute(
            "SELECT timestamp_ms, status_byte, note_midi, velocity, channel, event_type FROM midi_events WHERE session_id = ? ORDER BY timestamp_ms ASC",
            (session_id,),
        ).fetchall()

        target_notes = json.loads(exercise["target_notes_json"])
        scoring_rules = json.loads(exercise["scoring_rules_json"])
        skill_ids = json.loads(exercise["skill_ids_json"])

        result = score_midi_performance(
            target_notes=target_notes,
            midi_events=[dict(r) for r in event_rows],
            tempo_bpm=session["tempo_bpm"],
            scoring_rules=scoring_rules,
        )

        analysis_id = f"ana_{uuid.uuid4().hex[:12]}"
        conn.execute(
            "UPDATE practice_sessions SET completed_at = ?, status = 'completed' WHERE id = ?",
            (now, session_id),
        )
        conn.execute(
            """INSERT OR REPLACE INTO performance_analyses
               (id, session_id, exercise_id, analysis_version, note_accuracy, timing_accuracy,
                avg_timing_offset_ms, missed_notes_json, extra_notes_json, aligned_notes_json,
                summary_feedback, confidence, created_at)
               VALUES (?, ?, ?, 'det-v1.0', ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                analysis_id,
                session_id,
                session["exercise_id"],
                result.note_accuracy,
                result.timing_accuracy,
                result.avg_timing_offset_ms,
                json.dumps(result.missed_notes),
                json.dumps(result.extra_notes),
                json.dumps(result.aligned_notes),
                result.summary_feedback,
                result.confidence,
                now,
            ),
        )

        # Log evidence AND update Phase 4 learner skill state atomically
        combined_score = round((result.note_accuracy * 0.65) + (result.timing_accuracy * 0.35), 4)
        outcome = (
            "mastered_attempt" if combined_score >= 0.88
            else ("partial" if combined_score >= 0.60 else "needs_practice")
        )
        for skill_id in skill_ids:
            conn.execute(
                """INSERT INTO evidence_records
                   (id, learner_id, session_id, skill_id, source_type, observed_outcome, score, confidence, context_json, created_at)
                   VALUES (?, ?, ?, ?, 'midi_exercise', ?, ?, ?, ?, ?)""",
                (
                    f"ev_{uuid.uuid4().hex[:12]}",
                    session["learner_id"],
                    session_id,
                    skill_id,
                    outcome,
                    combined_score,
                    result.confidence,
                    json.dumps({"exercise_id": session["exercise_id"], "tempo_bpm": session["tempo_bpm"], "source_device": session["source_device"]}),
                    now,
                ),
            )
            update_skill_state_from_evidence(
                conn=conn,
                learner_id=session["learner_id"],
                skill_id=skill_id,
                observed_score=combined_score,
                evidence_confidence=result.confidence,
            )

    return PerformanceAnalysisOut(
        id=analysis_id,
        session_id=session_id,
        exercise_id=session["exercise_id"],
        analysis_version="det-v1.0",
        note_accuracy=result.note_accuracy,
        timing_accuracy=result.timing_accuracy,
        avg_timing_offset_ms=result.avg_timing_offset_ms,
        missed_notes=result.missed_notes,
        extra_notes=result.extra_notes,
        aligned_notes=result.aligned_notes,
        summary_feedback=result.summary_feedback,
        confidence=result.confidence,
        created_at=now,
    )


@router.get("/learners/{learner_id}/evidence")
def list_learner_evidence(learner_id: str) -> dict[str, object]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM evidence_records WHERE learner_id = ? ORDER BY created_at DESC",
            (learner_id,),
        ).fetchall()
    return {
        "learner_id": learner_id,
        "evidence": [
            {
                "id": r["id"],
                "session_id": r["session_id"],
                "skill_id": r["skill_id"],
                "observed_outcome": r["observed_outcome"],
                "score": r["score"],
                "confidence": r["confidence"],
                "context": json.loads(r["context_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ],
    }
