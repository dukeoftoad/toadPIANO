# Q/A — AI Tokens (Z.ai credentials) & Free Usage

Status snapshot for the Z.ai AI Tools integration (`feat/zai-ai-tools`):

| Token | Needed for | Status |
| :--- | :--- | :--- |
| **GitHub PAT** | Cloning / pushing branches / opening the PR | ✅ **Provided** (`ghp_…1tltnA`) — already used; no action needed |
| **Z.ai API credentials** | `ai-gateway` → every Z.ai skill (chat, vision, image, TTS, ASR, video, web_search, page_reader, agent) | ❌ **Not available — not required for free usage** (see below) |

## Free usage — no credentials needed (current mode)

The project runs on a free tier without Z.ai credentials, and toadPIANO is
built for exactly that. Nothing in this file is required to use the app:

- The Android app is fully functional offline: scoring, learner modeling,
  recommendations, and the grounded local tutor all run on-device.
- With no credentials, `ai-gateway` boots normally and reports
  `"sdk_configured": false`; every cloud tool answers `503 zai_not_configured`
  with a pointer back to this file, and the UI labels that state clearly.
- The Phase 7 tutor automatically stays on the grounded local fallback
  (`model_route = local_rules`) until a configured gateway appears.

Cloud Z.ai skills stay dormant-but-ready: paste credentials into the REMARK
section below at any time to unlock them, with zero code changes.

---

## Q/A

**Q1 — What exactly is missing?**
A single JSON file the Z.ai SDK reads, called `.z-ai-config`:

```json
{
  "baseUrl": "https://<your-zai-endpoint>",
  "apiKey": "<your-zai-api-key>"
}
```

**Q2 — Where do I get it?**
From your Z.ai account/console (API keys section). The `baseUrl` is the
endpoint your Z.ai plan provides for the web-dev SDK; the `apiKey` is the
secret key issued with it.

**Q3 — Where do I put it once I have it?**
Any one of these paths, readable by the machine running `ai-gateway`:

1. `ai-gateway/.z-ai-config` (next to `index.js`), or
2. `~/.z-ai-config` (user home), or
3. `/etc/.z-ai-config` (system-wide)

The SDK checks them in that order. Never commit the file — `ai-gateway/.env`
and credentials stay local; add the same values as secrets in your CI/CD if
you deploy the gateway.

**Q4 — How do I verify it works?**
```bash
cd ai-gateway && node index.js
curl -s http://127.0.0.1:8090/health        # → "sdk_configured": true
curl -s -X POST http://127.0.0.1:8090/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"messages":[{"role":"user","content":"Say hi to toadPIANO"}]}'
```

**Q5 — What happens if I don't provide it?**
Nothing breaks. `/api/v1/ai/*` returns `503 zai_gateway_unavailable` with a
pointer to this file, the Android Studio tab shows "key not configured", and
the app keeps running fully on its offline-first on-device intelligence.

**Q6 — Is any of this needed for GitHub operations?**
No. The GitHub PAT was already provided and has been used to push this
integration and open the pull request.

**Q7 — Can I rotate or change the key later?**
Yes — edit the `.z-ai-config` file and restart the gateway; no code changes
are needed anywhere.

---

## REMARK SECTION — PROVIDE THE TOKEN HERE

> **Action required:** paste the Z.ai credentials in one of the ways below
> (reply on the PR, or fill the file directly on the machine running the
> gateway).

```text
REMARK / TOKEN INPUT
─────────────────────────────────────────────────────────────────
Z.ai baseUrl : ______________________________________________
Z.ai apiKey  : ______________________________________________
Provided by  : ______________________________________________
Date         : ______________________________________________
Notes (plan limits, model preferences, expiry, etc.)
─────────────────────────────────────────────────────────────────
```

Equivalent shell one-liner once you have the values:

```bash
printf '{"baseUrl":"%s","apiKey":"%s"}\n' "<ZAI_BASE_URL>" "<ZAI_API_KEY>" > /etc/.z-ai-config
chmod 600 /etc/.z-ai-config
```

Or, when replying on the pull request, simply write:

```
REMARK: baseUrl = <ZAI_BASE_URL>
REMARK: apiKey  = <ZAI_API_KEY>
```

and the integrator will install the credentials onto the gateway host.
