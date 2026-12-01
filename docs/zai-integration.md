# toadPIANO × Z.ai — AI Tools Integration

toadPIANO now uses the **Z.ai SDK** (`z-ai-web-dev-sdk`) for *everything* AI:
skills (LLM, vision, image, TTS, ASR, web search, page reader), media
generation (images, video) and a bounded autonomous **agent** that chains
those skills toward a practice goal.

## Architecture

```
┌───────────────────────┐   HTTP   ┌──────────────────────┐   HTTPS+key   ┌──────────┐
│ Android app            │ ───────▶ │ FastAPI backend       │ ────────────▶ │ ai-gateway│ ──▶ Z.ai
│ (AI Studio tab,        │          │ /api/v1/ai/* router   │               │ (Node,    │      cloud
│  no key on device)     │          │ + agent_runs audit)   │               │  z-ai SDK)│
└───────────────────────┘           └──────────────────────┘               └──────────┘
```

- **ai-gateway/** — Node service wrapping every `z-ai-web-dev-sdk` capability.
  The *only* holder of the Z.ai credentials (`.z-ai-config`).
- **backend/app/routers/ai_tools.py** — REST surface `/api/v1/ai/*`; every call
  is audited into the Phase 7 `agent_runs` table (`model_route = 'zai:<tool>'`).
- **backend/app/modules/zai_tools.py** — typed Python client + tool catalog.
- **android/.../data/remote/AiToolsClient.kt** — zero-dependency client;
  the **Studio** tab gains a "Z.ai AI Tools" card (chat, web research, TTS
  playback, cover-art generation, agent runs).
- The Phase 7 tutor Model Router now prefers the Z.ai gateway
  (`zai_gateway:chat`), then `PIANO_LLM_*`, then the grounded offline tutor.

## Endpoint map

| Backend (`/api/v1/ai`) | Gateway | Z.ai SDK capability |
| :--- | :--- | :--- |
| `GET /tools` | `GET /health` | capability discovery |
| `POST /chat` | `/v1/chat` | `chat.completions.create` |
| `POST /vision` | `/v1/vision` | `chat.completions.createVision` |
| `POST /image` | `/v1/images/generate` | `images.generations.create` |
| `POST /tts` | `/v1/audio/tts` | `audio.tts.create` (≤1024 chars) |
| `POST /asr` | `/v1/audio/asr` | `audio.asr.create` |
| `POST /search` | `/v1/search` | `functions.invoke('web_search')` |
| `POST /reader` | `/v1/reader` | `functions.invoke('page_reader')` |
| `POST /video` + `/video/status` | `/v1/video/*` | `video.generations.create` + `async.result.query` |
| `POST /agent` | `/v1/agent` | bounded tool-loop agent (≤6 steps) |

## Setup

1. **Gateway**
   ```bash
   cd ai-gateway
   npm install
   GATEWAY_PORT=8090 GATEWAY_TOKEN=<optional-secret> node index.js
   ```
2. **Z.ai credentials (the token)** — provide `.z-ai-config` JSON
   (`{"baseUrl": "...", "apiKey": "..."}`) in the gateway working directory,
   the user home, or `/etc`. **Not yet available — fill the remark section in
   `docs/zai-token-qa.md`.**
3. **Backend** — nothing to install beyond existing deps; set
   `ZAI_GATEWAY_URL=http://127.0.0.1:8090` (default) and, if you enabled
   gateway auth, `ZAI_GATEWAY_TOKEN=<same-secret>`.
4. **Android** — rebuild; the Studio tab shows gateway status automatically.

## Behavior without the token (offline-first, by design)

| Layer | Behavior |
| :--- | :--- |
| Gateway | Boots fine; `/health` → `sdk_configured:false`; tools → `503 zai_not_configured` |
| Backend | `/api/v1/ai/*` → `503` + hint pointing to `docs/zai-token-qa.md`; tutor falls back |
| Android | Status line explains the missing key; on-device intelligence engine stays fully functional |

## Governance & safety

- Z.ai credentials never leave the gateway process (no key in the backend,
  no key in the APK).
- Optional `GATEWAY_TOKEN` shared secret on `/v1/*`; mirror in `ZAI_GATEWAY_TOKEN`.
- Every AI tool call is recorded in `agent_runs` with route, latency and a
  redacted output payload (base64 media stripped) — consistent with the
  Phase 7 bounded-agent audit model.
- The agent loop is step-bounded (max 6), tool-whitelisted (chat, web_search,
  page_reader, image, tts) and has no filesystem or shell access.
