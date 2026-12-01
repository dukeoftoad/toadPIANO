"""Z.ai AI Tools: Python client for the ai-gateway Node service.

Every Z.ai SDK capability (chat, vision, image, tts, asr, video, web_search,
page_reader, bounded agent) is exposed through `ai-gateway/` so Z.ai credentials
never reach clients or this process. Each call is audited into the Phase 7
`agent_runs` table with `model_route = 'zai:<tool>'` for transparent governance.

See docs/zai-integration.md and docs/zai-token-qa.md.
"""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import get_zai_gateway_settings
from app.db.database import db_session


class AiGatewayUnavailable(RuntimeError):
    """Raised when the ai-gateway is unreachable or lacks Z.ai credentials."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _settings() -> tuple[str, str, float]:
    return get_zai_gateway_settings()


def gateway_configured() -> bool:
    """True when the gateway answers /health with sdk_configured=true."""
    try:
        return bool(gateway_health().get("sdk_configured"))
    except Exception:
        return False


def gateway_health() -> dict[str, Any]:
    base, _, timeout = _settings()
    try:
        resp = httpx.get(f"{base}/health", timeout=timeout)
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        raise AiGatewayUnavailable(f"ai-gateway unreachable at {base}: {exc}") from exc


def call_gateway(path: str, payload: dict[str, Any], timeout: float | None = None) -> dict[str, Any]:
    """POST one tool call to the gateway; returns the envelope's `data` object."""
    base, token, default_timeout = _settings()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        resp = httpx.post(
            f"{base}{path}",
            json=payload,
            headers=headers,
            timeout=timeout or default_timeout,
        )
    except Exception as exc:
        raise AiGatewayUnavailable(f"ai-gateway unreachable at {base}{path}: {exc}") from exc

    if resp.status_code == 503:
        raise AiGatewayUnavailable(
            "Z.ai credentials are not configured on ai-gateway "
            "(503 zai_not_configured) — see docs/zai-token-qa.md"
        )
    if resp.status_code != 200:
        try:
            detail = resp.json().get("error", resp.text[:200])
        except Exception:
            detail = resp.text[:200]
        raise AiGatewayUnavailable(f"ai-gateway {path} failed (HTTP {resp.status_code}): {detail}")
    envelope = resp.json()
    if not envelope.get("ok"):
        raise AiGatewayUnavailable(f"ai-gateway {path} returned ok=false: {envelope}")
    return envelope.get("data", {})


# ---------------------------------------------------------------------------
# Skill wrappers (one per gateway tool)
# ---------------------------------------------------------------------------

def zai_chat(messages: list[dict[str, str]], system: str | None = None, thinking: str = "disabled") -> str:
    data = call_gateway("/v1/chat", {"messages": messages, "system": system, "thinking": thinking})
    return str(data.get("text", ""))


def zai_vision(messages: list[dict[str, Any]], thinking: str = "disabled") -> str:
    data = call_gateway("/v1/vision", {"messages": messages, "thinking": thinking})
    return str(data.get("text", ""))


def zai_generate_image(prompt: str, size: str | None = None) -> str:
    payload: dict[str, Any] = {"prompt": prompt}
    if size:
        payload["size"] = size
    return str(call_gateway("/v1/images/generate", payload).get("image_base64", ""))


def zai_tts(text: str, voice: str = "tongtong", speed: float = 1.0, fmt: str = "wav") -> dict[str, Any]:
    return call_gateway("/v1/audio/tts", {"text": text[:1024], "voice": voice, "speed": speed, "format": fmt})


def zai_asr(file_base64: str) -> dict[str, Any]:
    return call_gateway("/v1/audio/asr", {"file_base64": file_base64})


def zai_web_search(query: str, num: int = 5, recency_days: int | None = None) -> list[dict[str, Any]]:
    payload: dict[str, Any] = {"query": query, "num": num}
    if recency_days:
        payload["recency_days"] = recency_days
    return list(call_gateway("/v1/search", payload).get("results", []))


def zai_read_page(url: str) -> dict[str, Any]:
    return call_gateway("/v1/reader", {"url": url})


def zai_video_generate(prompt: str, **options: Any) -> dict[str, Any]:
    return call_gateway("/v1/video/generate", {"prompt": prompt, **options})


def zai_video_status(task_id: str) -> dict[str, Any]:
    return call_gateway("/v1/video/query", {"task_id": task_id})


def zai_run_agent(goal: str, max_steps: int = 6) -> dict[str, Any]:
    return call_gateway("/v1/agent", {"goal": goal, "max_steps": max_steps}, timeout=120.0)


# ---------------------------------------------------------------------------
# Audit: every tool call lands in agent_runs (Phase 7 governance model)
# ---------------------------------------------------------------------------

def log_ai_tool_run(
    tool: str,
    task_summary: str,
    output: dict[str, Any],
    latency_ms: int,
    learner_id: str | None = None,
    status: str = "completed",
) -> str:
    run_id = f"zai_{uuid.uuid4().hex[:12]}"
    slim = json.dumps({k: ("<omitted:base64>" if isinstance(v, str) and len(v) > 512 else v) for k, v in output.items()})
    with db_session() as conn:
        conn.execute(
            """INSERT INTO agent_runs
               (id, learner_id, role, task_summary, model_route, tool_calls_json, output_json, latency_ms, status, created_at)
               VALUES (?, ?, 'ai_tool', ?, ?, ?, ?, ?, ?, ?)""",
            (run_id, learner_id, task_summary[:200], f"zai:{tool}", json.dumps([tool]), slim[:4000], latency_ms, status, _utc_now()),
        )
    return run_id


# ---------------------------------------------------------------------------
# Tool catalog (served to the Android app for capability discovery)
# ---------------------------------------------------------------------------

def tool_catalog() -> dict[str, Any]:
    configured = gateway_configured()
    return {
        "gateway_configured": configured,
        "gateway_url": _settings()[0],
        "docs": "docs/zai-integration.md",
        "token_qa": "docs/zai-token-qa.md",
        "tools": [
            {"id": "chat", "route": "/v1/chat", "kind": "llm", "description": "Z.ai LLM chat (tutor answers, plans, explanations)"},
            {"id": "vision", "route": "/v1/vision", "kind": "multimodal", "description": "Analyze sheet-music photos or practice images"},
            {"id": "image_generate", "route": "/v1/images/generate", "kind": "media", "description": "Generate practice covers and illustrations"},
            {"id": "image_edit", "route": "/v1/images/edit", "kind": "media", "description": "Edit an image from a prompt"},
            {"id": "image_search", "route": "/v1/images/search", "kind": "media", "description": "Search reference images"},
            {"id": "tts", "route": "/v1/audio/tts", "kind": "audio", "description": "Speak tutor replies (wav/mp3/pcm)"},
            {"id": "asr", "route": "/v1/audio/asr", "kind": "audio", "description": "Transcribe a voice question"},
            {"id": "video_generate", "route": "/v1/video/generate", "kind": "media", "description": "Create a video generation task"},
            {"id": "video_query", "route": "/v1/video/query", "kind": "media", "description": "Poll a video generation task"},
            {"id": "web_search", "route": "/v1/search", "kind": "skill", "description": "Web research on technique, theory, repertoire"},
            {"id": "page_reader", "route": "/v1/reader", "kind": "skill", "description": "Read one web page for grounded facts"},
            {"id": "agent", "route": "/v1/agent", "kind": "agent", "description": "Bounded autonomous agent chaining the skills above"},
        ],
    }
