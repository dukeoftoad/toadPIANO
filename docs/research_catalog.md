# Phase 0 — Research Catalog & Technology Inventory

This catalog tracks candidate technologies evaluated for **Piano Learning Intelligence** before committing to stack choices (Blueprint Sections 9, 10, 15, and 19).

| ID | Category | Resource / Technology | Official Source | License | Platform / Deployment | Assessment & Phase Decision |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RES-001** | Android MIDI | Android Platform `android.media.midi` (`MidiManager`) | [Android MidiManager Docs](https://developer.android.com/reference/android/media/midi/MidiManager) | Apache-2.0 (AOSP) | Android API 23+ (USB & BLE MIDI) | **Adopt (Phase 2).** Native OS API with direct USB/BLE device discovery, hot-plug callbacks, and low-overhead `MidiReceiver` event callbacks. |
| **RES-002** | Native MIDI | Android NDK `AMidi` Native MIDI API | [Android Native MIDI Guide](https://developer.android.com/ndk/guides/audio/midi) | Apache-2.0 (AOSP) | Android NDK (C/C++) | **Defer (Phase 11).** Useful if ultra-low-latency C++ audio synthesis is needed later; Kotlin `MidiManager` is simpler and sufficient for Phase 2 scoring. |
| **RES-003** | Android UI | Jetpack Compose + Material 3 (BOM) | [Jetpack Compose BOM Docs](https://developer.android.com/develop/ui/compose/bom) | Apache-2.0 | Android Kotlin | **Adopt (Phase 1–3).** Declarative UI ideal for interactive piano keyboards, visual beat indicators, and clean Material 3 navigation. |
| **RES-004** | Local Persistence | AndroidX Room Persistence Library | [Android Room Docs](https://developer.android.com/training/data-storage/room) | Apache-2.0 | Android SQLite + KSP | **Adopt (Phase 1).** Compile-time SQL verification and offline-first local storage for sessions, MIDI events, and cached exercises. |
| **RES-005** | Backend API | FastAPI + Pydantic + Uvicorn | [FastAPI Docs](https://fastapi.tiangolo.com/) | MIT | Python 3.11+ (Local / Home Server / Cloud) | **Adopt (Phase 1).** Strong typed contracts, automatic OpenAPI docs, fast modular monolith structure, and easy future Python ML/AI integration. |
| **RES-006** | Operational DB & Graph | SQLite (WAL mode) with Relational Edge Tables | [FastAPI SQL Databases](https://fastapi.tiangolo.com/tutorial/sql-databases/) | Public Domain | Local / Single-node server | **Adopt (Phase 1–3).** Zero-ops single-file persistence; `knowledge_relations` edge table covers prerequisite graph queries cleanly without premature graph DB overhead. |
| **RES-007** | Learner Modeling | Rule-Based Evidence + Bayesian Knowledge Tracing (BKT) | Blueprint Section 9/10 | N/A (Algorithmic) | Backend / Local | **Stage for Phase 4.** Start with explicit evidence records (`evidence_records` table created in Phase 1/2) and deterministic scoring before adding probabilistic mastery models. |
| **RES-008** | Music / Score Notation | MusicXML / OpenSheetMusicDisplay / Verovio | Blueprint Section 10 | Open-source variants | Android WebView / Native | **Defer (Phase 3 metadata ready).** Phase 3 stores `midi_asset_ref` and structured `sections_json` so full sheet rendering can plug in cleanly later. |

## Open Hardware & Research Questions (Carried from Blueprint Section 22)

1. **Physical Piano MIDI Latency:** Measure round-trip event capture latency on the user's specific Android device + USB-C OTG / BLE MIDI piano during Phase 2 exit testing.
2. **Sparse Single-Learner Calibration:** Collect real practice evidence logs from Phases 2–3 before selecting between BKT, IRT, or weighted exponential decay in Phase 4.
3. **Sync Conflict Policy:** Phase 1–3 uses append-only session/evidence uploads; bidirectional content/profile conflict resolution will be formalized in Phase 4.
