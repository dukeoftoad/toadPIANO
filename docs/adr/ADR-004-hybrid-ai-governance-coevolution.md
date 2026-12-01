# ADR-004: Hybrid AI Routing, Critic Validation Gates & Co-Evolution Rollback

- **Status:** Accepted (Phases 7–10 Baseline)
- **Date:** 2026-12-01
- **Context:** Phases 7–10 introduce AI tutoring, generated bridge exercises, experiments, and longitudinal strategy adaptation. Unchecked LLM outputs risk music-theory hallucinations, privacy leaks, or silently corrupting trusted curriculum content.
- **Decision:**
  1. **Deterministic Core First:** MIDI scoring, prerequisite checks, and music-theory validation run deterministically without LLM calls.
  2. **Scoped Agent Runtime:** The AI Tutor receives only a bounded context summary (skill map, gaps, concepts), logs every run in `agent_runs`, and gracefully falls back to grounded local rules when offline or unconfigured.
  3. **Critic Gate:** Every generated artifact enters `generated_content_artifacts` in `proposed` state and must pass deterministic Critic checks (MIDI range 21–108, beat monotonicity, tempo bounds) before promotion to `experimental` or `established`.
  4. **Experiment Rollback:** Strategy experiments record explicit baseline vs. variant metrics and roll back to `baseline_v1` automatically if performance degrades.
- **Tradeoffs & Revisiting Triggers:** Revisit adding local on-device LLM inference on Android in Phase 11+ once model size/RAM budgets on target hardware are benchmarked.
