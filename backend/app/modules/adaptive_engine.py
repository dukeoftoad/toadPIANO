"""Phases 5 & 6: Learner Discovery/Assessment & Adaptive Recommendation Intelligence.

- Phase 5: Adaptive diagnostic task selection (highest uncertainty / information gain)
  and evidence-based gap detection (execution, rhythm, prerequisite, retention).
- Phase 6: Prerequisite-aware next-best-activity recommender with transparent rationale,
  alternatives, and accept/skip/defer response tracking.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from app.db.database import db_session
from app.modules.learner_model import get_learner_skill_map


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def select_diagnostic_task(learner_id: str) -> dict[str, Any]:
    """Phase 5: Pick the exercise targeting the skill with highest uncertainty & satisfied prerequisites."""
    skill_map = {s["skill_id"]: s for s in get_learner_skill_map(learner_id)}

    with db_session() as conn:
        prereq_rows = conn.execute(
            "SELECT source_id, target_id FROM knowledge_relations WHERE relation_type = 'prerequisite_of'"
        ).fetchall()
        exercises = [dict(r) for r in conn.execute("SELECT * FROM exercises WHERE status = 'published'").fetchall()]

    prereqs_by_skill: dict[str, list[str]] = {}
    for r in prereq_rows:
        prereqs_by_skill.setdefault(r["target_id"], []).append(r["source_id"])

    # Score candidate skills by uncertainty (information gain proxy) while favoring foundational skills first
    best_skill = None
    best_priority = -1.0
    for sid, state in skill_map.items():
        prereqs = prereqs_by_skill.get(sid, [])
        prereqs_ok = all(skill_map.get(p, {}).get("mastery_estimate", 0.0) >= 0.55 for p in prereqs)
        priority = state["uncertainty"] + (0.25 if prereqs_ok else -0.20)
        if state["evidence_count"] == 0:
            priority += 0.15
        if priority > best_priority:
            best_priority = priority
            best_skill = sid

    chosen_ex = None
    for ex in exercises:
        if best_skill in json.loads(ex["skill_ids_json"]):
            chosen_ex = ex
            break
    if not chosen_ex and exercises:
        chosen_ex = exercises[0]

    return {
        "learner_id": learner_id,
        "target_skill_id": best_skill,
        "skill_uncertainty": skill_map[best_skill]["uncertainty"] if best_skill in skill_map else 0.9,
        "diagnostic_exercise": {
            "id": chosen_ex["id"],
            "code": chosen_ex["code"],
            "title": chosen_ex["title"],
            "tempo_bpm": chosen_ex["tempo_bpm"],
            "instructions": chosen_ex["instructions"],
        } if chosen_ex else None,
        "rationale": f"Selected to reduce high uncertainty ({skill_map[best_skill]['uncertainty']:.2f}) on '{best_skill}' with minimal learner effort." if best_skill else "Baseline diagnostic.",
    }


def detect_learner_gaps(learner_id: str) -> list[dict[str, Any]]:
    """Phase 5: Inspect recent performance analyses & skill states to detect concrete learning gaps."""
    skill_map = get_learner_skill_map(learner_id)
    gaps: list[dict[str, Any]] = []

    with db_session() as conn:
        recent_analyses = conn.execute(
            """SELECT pa.*, ps.tempo_bpm
               FROM performance_analyses pa
               JOIN practice_sessions ps ON ps.id = pa.session_id
               WHERE ps.learner_id = ?
               ORDER BY pa.created_at DESC
               LIMIT 10""",
            (learner_id,),
        ).fetchall()

        for a in recent_analyses:
            if float(a["note_accuracy"]) >= 0.85 and float(a["timing_accuracy"]) < 0.75:
                gaps.append(
                    {
                        "gap_type": "execution_rhythm",
                        "exercise_id": a["exercise_id"],
                        "description": f"Accurate pitches ({int(a['note_accuracy']*100)}%) but uneven timing ({int(a['timing_accuracy']*100)}%, avg offset {a['avg_timing_offset_ms']:+.0f} ms).",
                        "suggested_bridge": "Use a slower metronome tempo ladder before increasing speed.",
                    }
                )
            elif float(a["note_accuracy"]) < 0.70:
                gaps.append(
                    {
                        "gap_type": "execution_note_accuracy",
                        "exercise_id": a["exercise_id"],
                        "description": f"Low note accuracy ({int(a['note_accuracy']*100)}%) on {a['exercise_id']}.",
                        "suggested_bridge": "Isolate missed notes hands-separately at -15 BPM.",
                    }
                )

        # Retention & unobserved skill gaps
        for st in skill_map:
            if st["evidence_count"] > 0 and st["retention_estimate"] < 0.65:
                gaps.append(
                    {
                        "gap_type": "retention",
                        "skill_id": st["skill_id"],
                        "description": f"Estimated retention on '{st['title']}' dipped to {int(st['retention_estimate']*100)}%.",
                        "suggested_bridge": "Schedule a 2-minute spaced-retrieval review drill.",
                    }
                )

    return gaps


def recommend_next_activity(learner_id: str) -> dict[str, Any]:
    """Phase 6: Transparent, prerequisite-aware next-best-activity recommender."""
    skill_map = {s["skill_id"]: s for s in get_learner_skill_map(learner_id)}
    now = _utc_now()

    with db_session() as conn:
        prereq_rows = conn.execute(
            "SELECT source_id, target_id FROM knowledge_relations WHERE relation_type = 'prerequisite_of'"
        ).fetchall()
        exercises = [dict(r) for r in conn.execute("SELECT * FROM exercises WHERE status = 'published' ORDER BY difficulty, code").fetchall()]
        repertoire = [dict(r) for r in conn.execute("SELECT * FROM repertoire_items WHERE status = 'published' ORDER BY difficulty").fetchall()]

        prereqs_by_skill: dict[str, list[str]] = {}
        for r in prereq_rows:
            prereqs_by_skill.setdefault(r["target_id"], []).append(r["source_id"])

        # 1. Check if any previously practiced skill is due for spaced review
        due_skill = None
        for sid, st in skill_map.items():
            if st["evidence_count"] > 0 and st["retention_estimate"] < 0.68:
                due_skill = st
                break

        action_type = "practice"
        target_type = "exercise"
        target_id = exercises[0]["id"] if exercises else "ex_middle_c_v1"
        rationale = "Starting with foundational Middle C anchor drill to establish baseline MIDI evidence."
        alternatives: list[dict[str, str]] = []

        if due_skill:
            action_type = "review"
            matching = [e for e in exercises if due_skill["skill_id"] in json.loads(e["skill_ids_json"])]
            if matching:
                target_id = matching[0]["id"]
            rationale = f"Spaced review recommended for '{due_skill['title']}' (retention estimate {int(due_skill['retention_estimate']*100)}%)."
        else:
            # 2. Find lowest-mastery skill whose prerequisites are satisfied (>= 0.70)
            candidates = []
            for sid, st in skill_map.items():
                prereqs = prereqs_by_skill.get(sid, [])
                prereqs_met = all(skill_map.get(p, {}).get("mastery_estimate", 0.0) >= 0.70 for p in prereqs)
                if prereqs_met and st["mastery_estimate"] < 0.85:
                    candidates.append(st)

            if candidates:
                candidates.sort(key=lambda s: (s["mastery_estimate"], -s["uncertainty"]))
                chosen_skill = candidates[0]
                matching = [e for e in exercises if chosen_skill["skill_id"] in json.loads(e["skill_ids_json"])]
                if matching:
                    target_id = matching[0]["id"]
                    action_type = "assess" if chosen_skill["evidence_count"] == 0 else "practice"
                    rationale = (
                        f"'{chosen_skill['title']}' has all prerequisites met with mastery {int(chosen_skill['mastery_estimate']*100)}% "
                        f"(uncertainty {chosen_skill['uncertainty']:.2f}). Practicing '{matching[0]['title']}' builds direct MIDI evidence."
                    )
            elif repertoire:
                # 3. All core exercises mastered -> suggest repertoire transfer!
                action_type = "repertoire"
                target_type = "repertoire"
                target_id = repertoire[0]["id"]
                rationale = f"Core prerequisite skills are strong—ready to transfer into '{repertoire[0]['title']}' by {repertoire[0]['composer']}."

        for ex in exercises[:3]:
            if ex["id"] != target_id:
                alternatives.append({"target_type": "exercise", "target_id": ex["id"], "title": ex["title"]})

        rec_id = f"rec_{uuid.uuid4().hex[:12]}"
        conn.execute(
            """INSERT INTO recommendations
               (id, learner_id, action_type, target_type, target_id, rationale, alternatives_json, learner_response, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)""",
            (rec_id, learner_id, action_type, target_type, target_id, rationale, json.dumps(alternatives), now),
        )

    return {
        "id": rec_id,
        "learner_id": learner_id,
        "action_type": action_type,
        "target_type": target_type,
        "target_id": target_id,
        "rationale": rationale,
        "alternatives": alternatives,
        "learner_response": "pending",
        "created_at": now,
    }


def respond_to_recommendation(rec_id: str, response: str) -> dict[str, Any]:
    now = _utc_now()
    with db_session() as conn:
        row = conn.execute("SELECT id FROM recommendations WHERE id = ?", (rec_id,)).fetchone()
        if not row:
            raise KeyError(f"Recommendation '{rec_id}' not found")
        conn.execute(
            "UPDATE recommendations SET learner_response = ?, responded_at = ? WHERE id = ?",
            (response, now, rec_id),
        )
    return {"id": rec_id, "learner_response": response, "responded_at": now}
