# ADR-003: Versioned Content Library & Deterministic Exercise Schema

- **Status:** Accepted (Phase 0/3 Baseline)
- **Date:** 2026-12-01
- **Context:** Blueprint Section 11 requires that educational content (concepts, skills, lessons, exercises, practice kits, repertoire) be authored, linked, delivered, and versioned without silently mutating historical evidence records.
- **Decision:**
  - Every content entity carries `version` (semantic string, e.g., `1.0.0`) and `status` (`draft`, `validated`, `published`, `retired`).
  - Exercises store structured `target_notes_json` (note MIDI number, beat onset, duration beats, hand hint) and `scoring_rules_json` (timing tolerance ms, chord window ms) so both Android (offline) and Backend (canonical) score identically.
  - Creating a new version of an exercise preserves prior rows so historical `practice_sessions` and `performance_analyses` remain auditable.
- **Tradeoffs & Revisiting Triggers:** Slightly more rows in `exercises` over time; trivially manageable in SQLite and essential for longitudinal co-evolution in Phase 10.
