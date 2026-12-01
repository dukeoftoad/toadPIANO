                                                                                                 

                                                                                                    
                                                                                                     
                                                                                                                   
   

from __future__ import annotations

import json
import struct
import uuid
from datetime import datetime, timezone
from typing import Any

from app.db.database import db_session


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


                                                                       
                                                           
                                                                       
def record_gap(learner_id: str | None, gap_type: str, skill_id: str | None, description: str, evidence_summary: str = "") -> dict[str, Any]:
    gap_id = f"gap_{uuid.uuid4().hex[:10]}"
    now = _utc_now()
    with db_session() as conn:
        conn.execute(
            """INSERT INTO gap_queue (id, learner_id, gap_type, skill_id, description, evidence_summary, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 'open', ?)""",
            (gap_id, learner_id, gap_type, skill_id, description, evidence_summary, now),
        )
    return {"id": gap_id, "gap_type": gap_type, "skill_id": skill_id, "status": "open", "created_at": now}


def create_experiment(
    hypothesis: str,
    strategy_name: str,
    baseline_config: dict[str, Any],
    variant_config: dict[str, Any],
    metric_name: str = "combined_score",
) -> dict[str, Any]:
    exp_id = f"exp_{uuid.uuid4().hex[:10]}"
    now = _utc_now()
    with db_session() as conn:
        conn.execute(
            """INSERT INTO experiments
               (id, hypothesis, strategy_name, baseline_config_json, variant_config_json, metric_name, status, rollback_version, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, 'running', 'baseline_v1', ?, ?)""",
            (exp_id, hypothesis, strategy_name, json.dumps(baseline_config), json.dumps(variant_config), metric_name, now, now),
        )
    return {"id": exp_id, "strategy_name": strategy_name, "status": "running", "rollback_version": "baseline_v1"}


def evaluate_or_rollback_experiment(
    exp_id: str,
    baseline_value: float,
    variant_value: float,
    force_rollback: bool = False,
) -> dict[str, Any]:
    now = _utc_now()
    improved = variant_value > baseline_value and not force_rollback
    status = "promoted" if improved else "rolled_back"
    notes = (
        f"Variant improved {variant_value:.3f} vs baseline {baseline_value:.3f}; promoted."
        if improved
        else f"Rolled back to baseline_v1 (variant {variant_value:.3f} vs baseline {baseline_value:.3f})."
    )
    with db_session() as conn:
        row = conn.execute("SELECT id FROM experiments WHERE id = ?", (exp_id,)).fetchone()
        if not row:
            raise KeyError(f"Experiment '{exp_id}' not found")
        conn.execute(
            """UPDATE experiments
               SET baseline_value = ?, variant_value = ?, status = ?, decision_notes = ?, updated_at = ?
               WHERE id = ?""",
            (baseline_value, variant_value, status, notes, now, exp_id),
        )
    return {
        "id": exp_id,
        "status": status,
        "baseline_value": baseline_value,
        "variant_value": variant_value,
        "decision_notes": notes,
    }


                                                                       
                                                     
                                                                       
def log_teaching_intervention(
    learner_id: str,
    skill_id: str,
    teaching_method: str,
    immediate_score: float,
    retention_score: float | None = None,
    transfer_score: float | None = None,
    context: dict[str, Any] | None = None,
    learner_feedback: str = "",
) -> dict[str, Any]:
    int_id = f"int_{uuid.uuid4().hex[:10]}"
    now = _utc_now()
    with db_session() as conn:
        conn.execute(
            """INSERT INTO teaching_interventions
               (id, learner_id, skill_id, teaching_method, context_json, immediate_score, retention_score, transfer_score, learner_feedback, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (int_id, learner_id, skill_id, teaching_method, json.dumps(context or {}), immediate_score, retention_score, transfer_score, learner_feedback, now),
        )
    return {"id": int_id, "teaching_method": teaching_method, "immediate_score": immediate_score, "retention_score": retention_score}


def summarize_teaching_strategies(learner_id: str) -> list[dict[str, Any]]:
                                                                                                 
    with db_session() as conn:
        rows = conn.execute(
            """SELECT teaching_method,
                      COUNT(*) AS sample_count,
                      ROUND(AVG(immediate_score), 3) AS avg_immediate,
                      ROUND(AVG(retention_score), 3) AS avg_retention,
                      ROUND(AVG(transfer_score), 3) AS avg_transfer
               FROM teaching_interventions
               WHERE learner_id = ?
               GROUP BY teaching_method
               ORDER BY avg_retention DESC, avg_immediate DESC""",
            (learner_id,),
        ).fetchall()
    return [
        {
            "teaching_method": r["teaching_method"],
            "sample_count": int(r["sample_count"]),
            "avg_immediate_score": r["avg_immediate"],
            "avg_retention_score": r["avg_retention"],
            "avg_transfer_score": r["avg_transfer"],
            "evidence_note": "Preliminary (N < 5)" if int(r["sample_count"]) < 5 else "Actionable trend",
        }
        for r in rows
    ]


                                                                       
                                                                           
                                                                       
PROGRESSIONS = {
    "C Major": {
        "scale_midi": [60, 62, 64, 65, 67, 69, 71, 72],
        "chords": [
            {"symbol": "C", "notes_midi": [48, 52, 55]},
            {"symbol": "Am", "notes_midi": [45, 48, 52]},
            {"symbol": "F", "notes_midi": [41, 45, 48]},
            {"symbol": "G", "notes_midi": [43, 47, 50]},
        ],
        "prompt": "Hold each left-hand chord for 4 beats while improvising a 3-note right-hand motif using only white keys (C4–C5).",
    },
    "G Major": {
        "scale_midi": [67, 69, 71, 72, 74, 76, 78, 79],
        "chords": [
            {"symbol": "G", "notes_midi": [43, 47, 50]},
            {"symbol": "Em", "notes_midi": [40, 43, 47]},
            {"symbol": "C", "notes_midi": [48, 52, 55]},
            {"symbol": "D", "notes_midi": [50, 54, 57]},
        ],
        "prompt": "Practice highlighting F#5 (MIDI 78) as a leading tone resolving back to G5 over the I-vi-IV-V progression.",
    },
    "A Minor": {
        "scale_midi": [57, 59, 60, 62, 64, 65, 67, 69],
        "chords": [
            {"symbol": "Am", "notes_midi": [45, 48, 52]},
            {"symbol": "F", "notes_midi": [41, 45, 48]},
            {"symbol": "C", "notes_midi": [48, 52, 55]},
            {"symbol": "G", "notes_midi": [43, 47, 50]},
        ],
        "prompt": "Create a lyrical call-and-response melody: end bar 2 on E4 (tension) and bar 4 on A4 (home).",
    },
}


def generate_creative_prompt(key_name: str = "C Major") -> dict[str, Any]:
    selected = PROGRESSIONS.get(key_name, PROGRESSIONS["C Major"])
    return {"key": key_name if key_name in PROGRESSIONS else "C Major", **selected}


def _encode_vlq(value: int) -> bytes:
                                                               
    buf = [value & 0x7F]
    value >>= 7
    while value > 0:
        buf.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(buf))


def encode_target_notes_to_smf(target_notes: list[dict[str, Any]], tempo_bpm: int = 80) -> bytes:
                                                                                              
    ticks_per_beat = 480
    microseconds_per_beat = int(60_000_000 / max(tempo_bpm, 30))

    raw_events: list[tuple[int, bytes]] = []
                                    
    raw_events.append((0, b"\xFF\x51\x03" + microseconds_per_beat.to_bytes(3, "big")))

    for n in target_notes:
        midi = max(0, min(127, int(n["midi"])))
        start_tick = int(round(float(n.get("beat", 0.0)) * ticks_per_beat))
        dur_ticks = max(60, int(round(float(n.get("duration_beats", 1.0)) * ticks_per_beat)))
        raw_events.append((start_tick, bytes([0x90, midi, 84])))
        raw_events.append((start_tick + dur_ticks, bytes([0x80, midi, 0])))

    raw_events.sort(key=lambda pair: pair[0])

    track_data = bytearray()
    prev_tick = 0
    for tick, msg in raw_events:
        delta = max(0, tick - prev_tick)
        track_data.extend(_encode_vlq(delta))
        track_data.extend(msg)
        prev_tick = tick

                             
    track_data.extend(b"\x00\xFF\x2F\x00")

    header = b"MThd" + struct.pack(">IHHH", 6, 0, 1, ticks_per_beat)
    track = b"MTrk" + struct.pack(">I", len(track_data)) + bytes(track_data)
    return header + track
