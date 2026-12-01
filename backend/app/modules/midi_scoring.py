"""Phase 2: Deterministic Piano/MIDI Performance Scoring Engine.

Compares captured MIDI note_on events against an exercise's target_notes list.
Handles both sequential melodies and simultaneous chords via beat alignment
and configurable timing tolerances. Pure deterministic logic with explicit
confidence calibration (Blueprint Sections 10 & 21).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ScoringResult:
    note_accuracy: float
    timing_accuracy: float
    avg_timing_offset_ms: float
    missed_notes: list[int]
    extra_notes: list[int]
    aligned_notes: list[dict[str, Any]]
    summary_feedback: str
    confidence: float


def score_midi_performance(
    target_notes: list[dict[str, Any]],
    midi_events: list[dict[str, Any]],
    tempo_bpm: int = 72,
    scoring_rules: dict[str, Any] | None = None,
) -> ScoringResult:
    rules = scoring_rules or {}
    timing_tolerance_ms = float(rules.get("timing_tolerance_ms", 180.0))

    # Filter to valid note_on presses (velocity > 0)
    note_ons = sorted(
        [
            e for e in midi_events
            if e.get("event_type") == "note_on" and int(e.get("velocity", 0)) > 0
        ],
        key=lambda e: int(e["timestamp_ms"]),
    )

    if not target_notes:
        return ScoringResult(
            note_accuracy=0.0,
            timing_accuracy=0.0,
            avg_timing_offset_ms=0.0,
            missed_notes=[],
            extra_notes=[int(e["note_midi"]) for e in note_ons],
            aligned_notes=[],
            summary_feedback="Exercise has no target notes defined.",
            confidence=0.0,
        )

    if not note_ons:
        return ScoringResult(
            note_accuracy=0.0,
            timing_accuracy=0.0,
            avg_timing_offset_ms=0.0,
            missed_notes=[int(t["midi"]) for t in target_notes],
            extra_notes=[],
            aligned_notes=[],
            summary_feedback="No MIDI note presses were captured. Check your MIDI connection or play the keys.",
            confidence=0.25,
        )

    ms_per_beat = 60000.0 / max(tempo_bpm, 30)
    first_target_beat = min(float(t.get("beat", 0.0)) for t in target_notes)
    anchor_ts = int(note_ons[0]["timestamp_ms"])

    # Compute expected timestamp for each target note relative to first played note
    targets_with_expected = [
        {
            "index": idx,
            "midi": int(t["midi"]),
            "beat": float(t.get("beat", idx)),
            "expected_ms": anchor_ts + (float(t.get("beat", idx)) - first_target_beat) * ms_per_beat,
        }
        for idx, t in enumerate(target_notes)
    ]

    used_event_indices: set[int] = set()
    aligned_notes: list[dict[str, Any]] = []
    missed_notes: list[int] = []
    timing_offsets: list[float] = []
    on_time_count = 0

    # Greedy nearest-in-time matching per target note (supports chords naturally)
    for target in targets_with_expected:
        best_idx: int | None = None
        best_abs_diff = float("inf")
        best_signed_diff = 0.0

        for ev_idx, ev in enumerate(note_ons):
            if ev_idx in used_event_indices:
                continue
            if int(ev["note_midi"]) != target["midi"]:
                continue
            signed_diff = float(ev["timestamp_ms"]) - target["expected_ms"]
            abs_diff = abs(signed_diff)
            if abs_diff < best_abs_diff:
                best_abs_diff = abs_diff
                best_signed_diff = signed_diff
                best_idx = ev_idx

        # Allow matching a pitch up to 2.5 beats away before treating as missed
        max_match_window_ms = max(ms_per_beat * 2.5, timing_tolerance_ms * 3.0)
        if best_idx is not None and best_abs_diff <= max_match_window_ms:
            used_event_indices.add(best_idx)
            is_on_time = best_abs_diff <= timing_tolerance_ms
            if is_on_time:
                on_time_count += 1
            timing_offsets.append(best_signed_diff)
            aligned_notes.append(
                {
                    "target_index": target["index"],
                    "midi": target["midi"],
                    "expected_ms": round(target["expected_ms"], 1),
                    "actual_ms": int(note_ons[best_idx]["timestamp_ms"]),
                    "offset_ms": round(best_signed_diff, 1),
                    "on_time": is_on_time,
                }
            )
        else:
            missed_notes.append(target["midi"])

    extra_notes = [
        int(ev["note_midi"])
        for ev_idx, ev in enumerate(note_ons)
        if ev_idx not in used_event_indices
    ]

    total_targets = len(target_notes)
    matched_count = len(aligned_notes)
    note_accuracy = round(matched_count / total_targets, 4)
    timing_accuracy = round(on_time_count / total_targets, 4)
    avg_offset = round(sum(timing_offsets) / len(timing_offsets), 1) if timing_offsets else 0.0

    # Confidence drops if capture is very noisy (many extra notes) or sparse
    noise_ratio = len(extra_notes) / max(total_targets, 1)
    confidence = round(max(0.35, min(0.98, 0.95 - 0.15 * min(noise_ratio, 3.0))), 2)

    if note_accuracy >= 0.95 and timing_accuracy >= 0.85 and not extra_notes:
        feedback = "Clean run! Accurate notes and steady timing—ready to bump tempo or move ahead."
    elif note_accuracy >= 0.85 and timing_accuracy < 0.85:
        direction = "rushing" if avg_offset < -30 else ("dragging" if avg_offset > 30 else "uneven")
        feedback = f"Good note accuracy ({int(note_accuracy * 100)}%), but timing was {direction} (avg {avg_offset:+.0f} ms). Try practicing with the metronome."
    elif missed_notes:
        feedback = f"Hit {matched_count}/{total_targets} target notes ({len(missed_notes)} missed, {len(extra_notes)} extra). Slow down the tempo and lock in the missed notes."
    else:
        feedback = f"Matched all target notes with {len(extra_notes)} extra keystrokes. Focus on clean finger lifts."

    return ScoringResult(
        note_accuracy=note_accuracy,
        timing_accuracy=timing_accuracy,
        avg_timing_offset_ms=avg_offset,
        missed_notes=missed_notes,
        extra_notes=extra_notes,
        aligned_notes=aligned_notes,
        summary_feedback=feedback,
        confidence=confidence,
    )
