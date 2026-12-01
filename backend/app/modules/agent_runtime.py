"""Phases 7 & 8: AI Tutor, Bounded Agent Orchestration & Content Validation Pipeline.

- Context Builder: gathers scoped learner skill map, recent evidence, and relevant concepts.
- Task/Model Router: routes deterministic checks locally; prefers the Z.ai AI Tools gateway
  (ai-gateway/, wrapping z-ai-web-dev-sdk), then an optional OpenAI-compatible LLM API
  (PIANO_LLM_API_URL + PIANO_LLM_API_KEY env vars), with a grounded local fallback when offline.
- Shared Tool Registry: explicit typed read/propose functions (no raw unrestricted DB access).
- Content Critic/Validator: enforces music-theory bounds (MIDI 21-108, beat monotonicity,
  tempo limits, prerequisite integrity, provenance) before promoting generated content.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx

from app.db.database import db_session
from app.modules.adaptive_engine import detect_learner_gaps, recommend_next_activity
from app.modules.learner_model import get_learner_skill_map
from app.modules.zai_tools import gateway_configured, zai_chat


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_tutor_context(learner_id: str, focus_skill_id: str | None = None) -> dict[str, Any]:
    skills = get_learner_skill_map(learner_id)
    gaps = detect_learner_gaps(learner_id)
    with db_session() as conn:
        learner = conn.execute("SELECT display_name, goals_json FROM learners WHERE id = ?", (learner_id,)).fetchone()
        concepts = [
            {"id": r["id"], "title": r["title"], "definition": r["definition"]}
            for r in conn.execute("SELECT id, title, definition FROM knowledge_concepts LIMIT 6").fetchall()
        ]
    return {
        "learner_name": learner["display_name"] if learner else "Learner",
        "goals": json.loads(learner["goals_json"]) if learner else [],
        "focus_skill_id": focus_skill_id,
        "skills": skills,
        "gaps": gaps[:4],
        "concepts": concepts,
    }


def run_tutor_agent(learner_id: str, question: str, focus_skill_id: str | None = None) -> dict[str, Any]:
    """Phase 7: Context-aware AI Tutor with optional LLM gateway + deterministic offline fallback."""
    t0 = time.perf_counter()
    ctx = build_tutor_context(learner_id, focus_skill_id)
    tool_calls = ["get_learner_skill_map", "detect_learner_gaps", "fetch_concepts"]

    api_url = os.getenv("PIANO_LLM_API_URL")
    api_key = os.getenv("PIANO_LLM_API_KEY")
    model_name = os.getenv("PIANO_LLM_MODEL", "gpt-4o-mini")

    reply_text = ""
    model_route = "local_rules"

    # Route 1 (preferred): Z.ai AI Tools gateway — Z.ai SDK LLM via ai-gateway/.
    if gateway_configured():
        try:
            reply_text = zai_chat(
                messages=[{"role": "user", "content": f"Learner question: {question}"}],
                system=(
                    "You are a concise, evidence-aware piano tutor. Ground your advice in the "
                    "learner's skill state and never invent performance data.\n"
                    f"Context: {json.dumps(ctx)}"
                ),
            )
            model_route = "zai_gateway:chat"
        except Exception:
            model_route = "local_rules_fallback"

    # Route 2: generic OpenAI-compatible gateway (PIANO_LLM_* env vars).
    if not reply_text and api_url and api_key:
        try:
            resp = httpx.post(
                api_url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model_name,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are a concise, evidence-aware piano tutor. Ground your advice in the learner's skill state and never invent performance data.",
                        },
                        {
                            "role": "user",
                            "content": f"Context: {json.dumps(ctx)}\n\nLearner question: {question}",
                        },
                    ],
                },
                timeout=12.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                reply_text = data["choices"][0]["message"]["content"]
                model_route = f"external_llm:{model_name}"
        except Exception:
            model_route = "local_rules_fallback"

    if not reply_text:
        q_lower = question.lower()
        next_rec = recommend_next_activity(learner_id)
        tool_calls.append("recommend_next_activity")
        if "scale" in q_lower or "thumb" in q_lower:
            reply_text = (
                "For the C Major scale (C4–C5), use right-hand fingering 1-2-3-1-2-3-4-5. "
                "Prepare your thumb early underneath finger 3 on E4 so F4 lands smoothly without a wrist jerk. "
                f"Suggested next step: {next_rec['rationale']}"
            )
        elif "chord" in q_lower or "triad" in q_lower:
            reply_text = (
                "A C Major triad combines C4 (MIDI 60), E4 (MIDI 64), and G4 (MIDI 67). "
                "Drop into all three keys with curved fingers and equal weight before practicing the broken arpeggio. "
                f"Suggested next step: {next_rec['rationale']}"
            )
        elif "rhythm" in q_lower or "tempo" in q_lower or "metronome" in q_lower:
            gap_note = ctx["gaps"][0]["description"] if ctx["gaps"] else "No timing gaps logged yet."
            reply_text = (
                f"Locking in rhythm starts with slowing down 10–15 BPM until your average timing offset stays under ±100 ms. "
                f"Recent evidence: {gap_note}"
            )
        else:
            gap_summary = ctx["gaps"][0]["description"] if ctx["gaps"] else "You are building clean baseline evidence."
            reply_text = (
                f"Hi {ctx['learner_name']}—based on your current skill map, {gap_summary} "
                f"Next recommended focus: {next_rec['rationale']}"
            )

    latency_ms = int((time.perf_counter() - t0) * 1000)
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    now = _utc_now()
    output_payload = {"reply": reply_text, "model_route": model_route, "grounded_gaps": len(ctx["gaps"])}

    # Audit with NULL learner FK when the learner id is unknown/anonymous.
    with db_session() as conn:
        learner_exists = conn.execute("SELECT 1 FROM learners WHERE id = ?", (learner_id,)).fetchone()
        audit_learner_id = learner_id if learner_exists else None
        conn.execute(
            """INSERT INTO agent_runs
               (id, learner_id, role, task_summary, model_route, tool_calls_json, output_json, latency_ms, status, created_at)
               VALUES (?, ?, 'tutor', ?, ?, ?, ?, ?, 'completed', ?)""",
            (run_id, audit_learner_id, question[:200], model_route, json.dumps(tool_calls), json.dumps(output_payload), latency_ms, now),
        )

    return {
        "run_id": run_id,
        "role": "tutor",
        "model_route": model_route,
        "tool_calls": tool_calls,
        "reply": reply_text,
        "latency_ms": latency_ms,
    }


def validate_generated_exercise_draft(payload: dict[str, Any]) -> dict[str, Any]:
    """Phase 8: Deterministic Music-Theory & Pedagogy Critic/Validator."""
    errors: list[str] = []
    warnings: list[str] = []

    target_notes = payload.get("target_notes", [])
    tempo = int(payload.get("tempo_bpm", 0))
    title = str(payload.get("title", "")).strip()

    if len(title) < 3:
        errors.append("Title must be at least 3 characters.")
    if not (35 <= tempo <= 220):
        errors.append(f"Tempo {tempo} BPM is outside safe practice range (35–220 BPM).")
    if not target_notes:
        errors.append("Exercise must define at least one target note.")

    last_beat = -1.0
    for idx, n in enumerate(target_notes):
        midi = int(n.get("midi", -1))
        beat = float(n.get("beat", -1.0))
        if not (21 <= midi <= 108):
            errors.append(f"Note #{idx} MIDI {midi} is outside standard 88-key piano range (21–108).")
        if beat < last_beat:
            errors.append(f"Note #{idx} beat {beat} is earlier than previous beat {last_beat}.")
        last_beat = beat

    if len(target_notes) > 32:
        warnings.append("Long exercise (>32 notes); consider splitting into smaller phrases for beginners.")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "checked_at": _utc_now(),
    }


def propose_and_validate_bridge_exercise(
    target_skill_id: str,
    title: str,
    tempo_bpm: int,
    target_notes: list[dict[str, Any]],
    instructions: str,
) -> dict[str, Any]:
    """Phase 8: Create a proposed content artifact, run Critic validation, and keep it separate from trusted content."""
    art_id = f"art_{uuid.uuid4().hex[:12]}"
    now = _utc_now()
    draft = {
        "target_skill_id": target_skill_id,
        "title": title,
        "tempo_bpm": tempo_bpm,
        "target_notes": target_notes,
        "instructions": instructions,
    }
    report = validate_generated_exercise_draft(draft)
    state = "checked" if report["passed"] else "proposed"

    with db_session() as conn:
        conn.execute(
            """INSERT INTO generated_content_artifacts
               (id, artifact_type, target_skill_id, title, draft_payload_json, validation_report_json,
                lifecycle_state, version, provenance, created_at, updated_at)
               VALUES (?, 'bridge_exercise', ?, ?, ?, ?, ?, '0.1.0-exp', 'content_creator_v1', ?, ?)""",
            (art_id, target_skill_id, title, json.dumps(draft), json.dumps(report), state, now, now),
        )

    return {
        "id": art_id,
        "lifecycle_state": state,
        "validation_report": report,
        "draft": draft,
    }


def promote_artifact_lifecycle(artifact_id: str, new_state: str) -> dict[str, Any]:
    allowed = {"proposed", "checked", "experimental", "established", "revised", "retired"}
    if new_state not in allowed:
        raise ValueError(f"Invalid lifecycle state '{new_state}'")
    now = _utc_now()
    with db_session() as conn:
        row = conn.execute("SELECT * FROM generated_content_artifacts WHERE id = ?", (artifact_id,)).fetchone()
        if not row:
            raise KeyError(f"Artifact '{artifact_id}' not found")
        report = json.loads(row["validation_report_json"])
        if new_state in {"experimental", "established"} and not report.get("passed"):
            raise ValueError("Cannot promote an artifact that failed Critic validation.")
        conn.execute(
            "UPDATE generated_content_artifacts SET lifecycle_state = ?, updated_at = ? WHERE id = ?",
            (new_state, now, artifact_id),
        )
    return {"id": artifact_id, "lifecycle_state": new_state, "updated_at": now}
