# toadPIANO AI Tools Gateway

Node service that exposes **every** `z-ai-web-dev-sdk` capability to the
toadPIANO backend and app over plain HTTP. Nothing else in the repo needs
Node or the Z.ai credentials — this service is the single holder of the key.

## Skills exposed

| Route | Z.ai SDK call | Purpose |
| :--- | :--- | :--- |
| `POST /v1/chat` | `chat.completions.create` | LLM chat (tutor, agents) |
| `POST /v1/vision` | `chat.completions.createVision` | Sheet-music / image Q&A |
| `POST /v1/images/generate` | `images.generations.create` | Practice-art generation |
| `POST /v1/images/edit` | `images.generations.edit` | Image edit |
| `POST /v1/images/search` | `images.search.create` | Reference image search |
| `POST /v1/audio/tts` | `audio.tts.create` | Spoken tutor replies |
| `POST /v1/audio/asr` | `audio.asr.create` | Voice questions → text |
| `POST /v1/video/generate` | `video.generations.create` | Video task creation |
| `POST /v1/video/query` | `async.result.query` | Video task status/URL |
| `POST /v1/search` | `functions.invoke('web_search')` | Music-theory research |
| `POST /v1/reader` | `functions.invoke('page_reader')` | Read one page |
| `POST /v1/agent` | bounded loop over the skills above | Autonomous goal runner |
| `GET /health` | — | Liveness + `sdk_configured` |
| `GET /v1/audit` | — | Last 100 tool calls |

## Run

```bash
cd ai-gateway
npm install
GATEWAY_PORT=8090 node index.js        # or: npm start
```

Credentials: the SDK reads a `.z-ai-config` JSON file — `{"baseUrl": "...", "apiKey": "..."}` —
from the gateway working directory, the user home directory, or `/etc`.
Without it the gateway still boots and `/health` reports `sdk_configured: false`;
every tool returns `503 zai_not_configured`. See **`docs/zai-token-qa.md`** to provide the key.

Security: set `GATEWAY_TOKEN` to require `Authorization: Bearer <token>` on all
`/v1/*` routes and mirror it in the backend's `ZAI_GATEWAY_TOKEN`. Keep the
gateway bound to localhost — the FastAPI backend is the only intended caller.
