                                                         

                                                                             
                                                                          
                                                                             
                                                                          
   

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.modules import zai_tools
from app.modules.zai_tools import AiGatewayUnavailable, tool_catalog

router = APIRouter(prefix="/api/v1/ai", tags=["Z.ai AI Tools (chat, vision, image, tts, asr, search, reader, video, agent)"])


def _run(tool: str, task_summary: str, call: Any, learner_id: str | None = None) -> dict[str, Any]:
                                                                           
    t0 = time.perf_counter()
    try:
        data = call()
    except AiGatewayUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "zai_gateway_unavailable",
                "tool": tool,
                "hint": f"{exc} — see docs/zai-token-qa.md to provide the Z.ai credentials",
            },
        ) from exc
    latency_ms = int((time.perf_counter() - t0) * 1000)
    run_id = zai_tools.log_ai_tool_run(tool, task_summary, data if isinstance(data, dict) else {"result": data}, latency_ms, learner_id)
    return {"ok": True, "tool": tool, "run_id": run_id, "latency_ms": latency_ms, "data": data}


                                                                          

class ChatIn(BaseModel):
    messages: list[dict[str, str]] = Field(..., min_length=1)
    system: str | None = None
    learner_id: str | None = None
    thinking: str = "disabled"


class VisionIn(BaseModel):
    messages: list[dict[str, Any]] = Field(..., min_length=1, description="Multimodal content items, e.g. image_url")
    thinking: str = "disabled"


class ImageIn(BaseModel):
    prompt: str = Field(..., min_length=2, max_length=1200)
    size: str | None = None


class TtsIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=1024)
    voice: str = "tongtong"
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    format: str = "wav"
    learner_id: str | None = None


class AsrIn(BaseModel):
    file_base64: str


class SearchIn(BaseModel):
    query: str = Field(..., min_length=2, max_length=400)
    num: int = Field(default=5, ge=1, le=10)
    recency_days: int | None = Field(default=None, ge=1, le=365)
    learner_id: str | None = None


class ReaderIn(BaseModel):
    url: str


class VideoGenerateIn(BaseModel):
    prompt: str
    image_url: str | None = None
    quality: str = "quality"
    with_audio: bool = False
    duration: int | None = None
    fps: int | None = None
    size: str | None = None


class VideoQueryIn(BaseModel):
    task_id: str


class AgentIn(BaseModel):
    goal: str = Field(..., min_length=4, max_length=800)
    max_steps: int = Field(default=6, ge=1, le=6)
    learner_id: str | None = None


                                                                            

@router.get("/tools")
def list_ai_tools() -> dict[str, Any]:
    return tool_catalog()


@router.post("/chat")
def ai_chat(payload: ChatIn) -> dict[str, Any]:
    summary = payload.messages[-1].get("content", "")[:160] if payload.messages else "chat"
    return _run("chat", summary, lambda: {"text": zai_tools.zai_chat(payload.messages, payload.system, payload.thinking)}, payload.learner_id)


@router.post("/vision")
def ai_vision(payload: VisionIn) -> dict[str, Any]:
    return _run("vision", "vision analysis", lambda: {"text": zai_tools.zai_vision(payload.messages, payload.thinking)})


@router.post("/image")
def ai_image(payload: ImageIn) -> dict[str, Any]:
    return _run("image_generate", payload.prompt, lambda: {"image_base64": zai_tools.zai_generate_image(payload.prompt, payload.size)})


@router.post("/tts")
def ai_tts(payload: TtsIn) -> dict[str, Any]:
    result = _run("tts", payload.text[:160], lambda: zai_tools.zai_tts(payload.text, payload.voice, payload.speed, payload.format), payload.learner_id)
    result["data"]["content_type"] = f"audio/{payload.format}"
    return result


@router.post("/asr")
def ai_asr(payload: AsrIn) -> dict[str, Any]:
    return _run("asr", "voice transcription", lambda: zai_tools.zai_asr(payload.file_base64))


@router.post("/search")
def ai_search(payload: SearchIn) -> dict[str, Any]:
    return _run("web_search", payload.query, lambda: {"results": zai_tools.zai_web_search(payload.query, payload.num, payload.recency_days)}, payload.learner_id)


@router.post("/reader")
def ai_reader(payload: ReaderIn) -> dict[str, Any]:
    return _run("page_reader", payload.url, lambda: zai_tools.zai_read_page(payload.url))


@router.post("/video")
def ai_video_generate(payload: VideoGenerateIn) -> dict[str, Any]:
    return _run("video_generate", payload.prompt, lambda: zai_tools.zai_video_generate(payload.prompt, image_url=payload.image_url, quality=payload.quality, with_audio=payload.with_audio, duration=payload.duration, fps=payload.fps, size=payload.size))


@router.post("/video/status")
def ai_video_status(payload: VideoQueryIn) -> dict[str, Any]:
    return _run("video_query", payload.task_id, lambda: zai_tools.zai_video_status(payload.task_id))


@router.post("/agent")
def ai_agent(payload: AgentIn) -> dict[str, Any]:
    return _run("agent", payload.goal, lambda: zai_tools.zai_run_agent(payload.goal, payload.max_steps), payload.learner_id)
