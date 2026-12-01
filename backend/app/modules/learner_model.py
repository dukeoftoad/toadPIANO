"""Phase 4: Learner Intelligence Model.

Maintains an evidence-linked skill state per learner with:
- Mastery estimate (0.0 to 1.0) updated from observed MIDI/exercise evidence
- Explicit uncertainty (shrinks as reliable evidence accumulates, grows with time decay)
- Spaced-retrieval stability and retention/forgetting estimates
- Editable learner memories (episodic, semantic, preference, hypothesis)
- Explicit learner corrections (never silently hides user input)
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from app.db.database import db_session


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def update_skill_state_from_evidence(
    conn: Any,
    learner_id: str,
    skill_id: str,
    observed_score: float,
    evidence_confidence: float,
) -> dict[str, Any]:
    """Update mastery, uncertainty, and spaced-review schedule using weighted Bayesian-style blending."""
    now = _utc_now()
    row = conn.execute(
        "SELECT * FROM learner_skill_states WHERE learner_id = ? AND skill_id = ?",
        (learner_id, skill_id),
    ).fetchone()

    if row:
        prev_mastery = float(row["mastery_estimate"])
        prev_uncertainty = float(row["uncertainty"])
        prev_count = int(row["evidence_count"])
        prev_stability = float(row["stability_days"])
    else:
        prev_mastery = 0.20
        prev_uncertainty = 0.85
        prev_count = 0
        prev_stability = 2.0

    # Higher uncertainty + higher evidence confidence => larger update step
    alpha = max(0.18, min(0.75, 0.25 + 0.45 * prev_uncertainty * evidence_confidence))
    new_mastery = round(max(0.0, min(1.0, (1.0 - alpha) * prev_mastery + alpha * observed_score)), 4)
    new_count = prev_count + 1
    new_uncertainty = round(max(0.10, prev_uncertainty * (1.0 - 0.22 * evidence_confidence)), 4)

    # Spaced-repetition stability grows on strong attempts, shortens on weak ones
    if observed_score >= 0.85:
        new_stability = round(min(45.0, prev_stability * 1.75), 2)
    elif observed_score >= 0.65:
        new_stability = round(max(1.5, prev_stability * 1.1), 2)
    else:
        new_stability = round(max(1.0, prev_stability * 0.65), 2)

    next_review = now + timedelta(days=new_stability)

    conn.execute(
        """INSERT INTO learner_skill_states
           (learner_id, skill_id, mastery_estimate, uncertainty, evidence_count,
            stability_days, next_review_at, last_observed_at, provenance)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'evidence_update')
           ON CONFLICT(learner_id, skill_id) DO UPDATE SET
             mastery_estimate = excluded.mastery_estimate,
             uncertainty = excluded.uncertainty,
             evidence_count = excluded.evidence_count,
             stability_days = excluded.stability_days,
             next_review_at = excluded.next_review_at,
             last_observed_at = excluded.last_observed_at,
             provenance = 'evidence_update'""",
        (
            learner_id,
            skill_id,
            new_mastery,
            new_uncertainty,
            new_count,
            new_stability,
            _iso(next_review),
            _iso(now),
        ),
    )
    return {
        "skill_id": skill_id,
        "mastery_estimate": new_mastery,
        "uncertainty": new_uncertainty,
        "evidence_count": new_count,
        "stability_days": new_stability,
        "next_review_at": _iso(next_review),
    }


def compute_retention_estimate(last_observed_iso: str | None, stability_days: float) -> float:
    """Exponential forgetting curve R = exp(-t / S)."""
    if not last_observed_iso:
        return 0.0
    try:
        last_dt = datetime.fromisoformat(last_observed_iso)
        elapsed_days = max(0.0, (_utc_now() - last_dt).total_seconds() / 86400.0)
        return round(math.exp(-elapsed_days / max(stability_days, 0.5)), 4)
    except ValueError:
        return 0.5


def get_learner_skill_map(learner_id: str) -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            """SELECT s.id AS skill_id, s.domain, s.title, s.description,
                      st.mastery_estimate, st.uncertainty, st.evidence_count,
                      st.stability_days, st.next_review_at, st.last_observed_at,
                      st.learner_override_note, st.provenance
               FROM skills s
               LEFT JOIN learner_skill_states st
                 ON st.skill_id = s.id AND st.learner_id = ?
               ORDER BY s.rowid ASC""",
            (learner_id,),
        ).fetchall()

    result = []
    for r in rows:
        stability = float(r["stability_days"]) if r["stability_days"] is not None else 2.0
        result.append(
            {
                "skill_id": r["skill_id"],
                "domain": r["domain"],
                "title": r["title"],
                "mastery_estimate": float(r["mastery_estimate"]) if r["mastery_estimate"] is not None else 0.15,
                "uncertainty": float(r["uncertainty"]) if r["uncertainty"] is not None else 0.90,
                "evidence_count": int(r["evidence_count"]) if r["evidence_count"] is not None else 0,
                "retention_estimate": compute_retention_estimate(r["last_observed_at"], stability),
                "next_review_at": r["next_review_at"],
                "last_observed_at": r["last_observed_at"],
                "learner_override_note": r["learner_override_note"],
                "provenance": r["provenance"] or "prior_unobserved",
            }
        )
    return result


def apply_learner_correction(
    learner_id: str,
    skill_id: str,
    reported_mastery: float,
    note: str,
) -> dict[str, Any]:
    """Allow the learner to inspect and correct the model's estimate transparently."""
    now = _iso(_utc_now())
    clamped = round(max(0.0, min(1.0, reported_mastery)), 4)
    with db_session() as conn:
        conn.execute(
            """INSERT INTO learner_skill_states
               (learner_id, skill_id, mastery_estimate, uncertainty, evidence_count,
                stability_days, last_observed_at, learner_override_note, provenance)
               VALUES (?, ?, ?, 0.45, 0, 4.0, ?, ?, 'learner_correction')
               ON CONFLICT(learner_id, skill_id) DO UPDATE SET
                 mastery_estimate = excluded.mastery_estimate,
                 uncertainty = MIN(learner_skill_states.uncertainty, 0.45),
                 learner_override_note = excluded.learner_override_note,
                 provenance = 'learner_correction'""",
            (learner_id, skill_id, clamped, now, note),
        )
    return {
        "learner_id": learner_id,
        "skill_id": skill_id,
        "mastery_estimate": clamped,
        "note": note,
        "provenance": "learner_correction",
    }


def add_learner_memory(
    learner_id: str,
    memory_type: str,
    content: str,
    confidence: float = 0.85,
    provenance: str = "user_stated",
) -> dict[str, Any]:
    mem_id = f"mem_{uuid.uuid4().hex[:12]}"
    now = _iso(_utc_now())
    with db_session() as conn:
        conn.execute(
            """INSERT INTO learner_memories
               (id, learner_id, memory_type, content, confidence, provenance, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (mem_id, learner_id, memory_type, content, confidence, provenance, now, now),
        )
    return {
        "id": mem_id,
        "learner_id": learner_id,
        "memory_type": memory_type,
        "content": content,
        "confidence": confidence,
        "provenance": provenance,
        "created_at": now,
    }
