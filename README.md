# Piano Learning Intelligence (Complete Phases 0–11)

A personal, adaptive, MIDI-connected Android piano learning system implementing all 12 phases (Phases 0–11) of the **Piano Learning Intelligence Master Project Blueprint (v1.0)**.

## Implemented Roadmap (Phases 0–11)

| Phase | Scope | Key Modules |
| :--- | :--- | :--- |
| **Phase 0** | Research catalog, stack candidates, ADRs | `docs/research_catalog.md`, `docs/adr/ADR-001..004` |
| **Phase 1** | Android Kotlin/Compose shell, FastAPI + SQLite modular monolith, Room, CI | `android/`, `backend/`, `.github/workflows/ci.yml` |
| **Phase 2** | Native `MidiManager` USB/BLE capture, virtual keyboard, `AudioTrack` metronome/synth, deterministic scoring & evidence log | `android/.../midi/`, `audio/`, `scoring/`, `backend/app/modules/midi_scoring.py` |
| **Phase 3** | Skill/concept prerequisite graph, stages, modules, lessons, exercises, practice kits, public-domain repertoire & semantic versioning | `backend/app/modules/content_seed.py`, `routers/content.py`, `android/.../content/` |
| **Phase 4** | Evidence-linked Learner Intelligence Model (mastery, uncertainty, forgetting curve, memories, transparent user corrections) | `backend/app/modules/learner_model.py`, `android/.../intelligence/` |
| **Phase 5** | Adaptive diagnostic task selection (highest uncertainty) & structured gap detection | `backend/app/modules/adaptive_engine.py` |
| **Phase 6** | Prerequisite-aware next-best-activity recommender with rationale & accept/skip/defer tracking | `backend/app/modules/adaptive_engine.py`, `routers/intelligence.py` |
| **Phase 7** | Bounded AI Tutor & Agent Runtime (Context Builder, Model Router with optional LLM gateway + local fallback, `agent_runs` audit log) | `backend/app/modules/agent_runtime.py`, `routers/agents_evolution.py` |
| **Phase 8** | Content generation proposals + automated Music-Theory Critic/Validator & lifecycle promotion gate (`proposed` → `checked` → `experimental` → `established`) | `backend/app/modules/agent_runtime.py` |
| **Phase 9** | Research catalog, Gap Queue & Controlled Experiments with automatic/manual rollback | `backend/app/modules/evolution_and_expansion.py` |
| **Phase 10** | Co-evolution longitudinal teaching-strategy intervention logging & contextual effectiveness summaries | `backend/app/modules/evolution_and_expansion.py` |
| **Phase 11** | Creative Improvisation & Chord Progression Studio + valid binary Standard MIDI File (`.mid`) export | `backend/app/modules/evolution_and_expansion.py`, `android/.../ui/PianoApp.kt` |

## Z.ai AI Tools (Skills → Agents → Everything)

The app integrates the **Z.ai SDK** (`z-ai-web-dev-sdk`) end-to-end:

- **`ai-gateway/`** — Node service exposing every Z.ai capability over HTTP: LLM chat, vision, image generation/edit/search, TTS, ASR, video generation, `web_search`, `page_reader`, plus a **bounded autonomous agent** (≤6 steps, tool-whitelisted) chaining those skills. The gateway is the single holder of the Z.ai credentials.
- **Backend `/api/v1/ai/*`** — FastAPI proxy + tool catalog + full `agent_runs` audit for every call; the Phase 7 tutor Model Router now prefers the Z.ai gateway (`zai_gateway:chat` → `PIANO_LLM_*` → offline fallback).
- **Android Studio tab** — new "Z.ai AI Tools" card: Ask Z.ai (LLM), Research Web, Speak Reply (TTS playback), Imagine Cover Art (image generation), Run Agent (4-week practice plans), with live gateway status.
- **Setup & token:** run `ai-gateway` (`npm install && node index.js`), then provide Z.ai credentials (`.z-ai-config`). The token is **not yet available** — see **`docs/zai-token-qa.md`** (Q/A + remark section to provide it) and `docs/zai-integration.md` for the architecture. Everything degrades gracefully: 503 + offline-first fallback until the key lands.

## Quick Start

### 1. Run & Test the Backend (Python 3.11+)

```bash
cd backend
pip install -r requirements.txt
python -m unittest discover -s tests -v
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Interactive OpenAPI docs: `http://localhost:8000/docs`. To enable an external OpenAI-compatible LLM for the Phase 7 AI Tutor, set `PIANO_LLM_API_URL`, `PIANO_LLM_API_KEY`, and `PIANO_LLM_MODEL` (otherwise the grounded local tutor runs automatically offline).

### 2. Build the Android Mobile APK

* **GitHub Actions (recommended):** Push to GitHub; `.github/workflows/ci.yml` runs all backend tests, runs Android JUnit tests, and uploads `app-debug.apk` as a downloadable artifact.
* **Android Studio:** Open `android/` with JDK 17 and Android SDK 35, then run on any Android 8.0+ (API 26+) device with USB-C/BLE MIDI or touch playback.

### 3. Connecting the app to the backend (optional)

The Android app is fully functional offline — the on-device intelligence engine handles scoring, learner modeling, recommendations and the tutor. When a backend is reachable, the app reports it in the top bar:

* **Emulator:** `http://10.0.2.2:8000` resolves to your host machine, so `uvicorn app.main:app --port 8000` on the host "just works" (cleartext HTTP is enabled for this local development path).
* **Physical device:** run your computer and phone on the same LAN and pass your host IP when constructing `BackendApiClient`, e.g. `BackendApiClient("http://192.168.1.20:8000/api/v1")`.

### 4. Android app architecture

```
android/app/src/main/java/com/pianointelligence/app/
├── MainActivity.kt              # Compose entry, wires MIDI + audio + Room + API client
├── midi/AndroidMidiController.kt       # MidiManager USB/BLE discovery + virtual note bridge
├── audio/MetronomeAndSynthEngine.kt    # AudioTrack metronome & piano-preview synth (zero assets)
├── scoring/ExerciseScoringEngine.kt    # Deterministic offline scoring (mirrors backend midi_scoring.py)
├── intelligence/LearnerIntelligenceEngine.kt  # Mastery/uncertainty model + recommender + tutor
├── content/SeedContentRepository.kt    # Skills graph, exercises, kits, repertoire, improv prompts
├── data/local/                  # Room: AppDatabase, PianoDao, session & skill-state entities
└── data/remote/BackendApiClient.kt     # Optional FastAPI health/session client (offline-first)
```

