from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.modules.adaptive_engine import (
    detect_learner_gaps,
    recommend_next_activity,
    respond_to_recommendation,
    select_diagnostic_task,
)
from app.modules.learner_model import (
    add_learner_memory,
    apply_learner_correction,
    get_learner_skill_map,
)

router = APIRouter(prefix="/api/v1/intelligence", tags=["Phases 4–6: Learner Model, Discovery & Adaptive Planning"])


class SkillCorrectionIn(BaseModel):
    skill_id: str
    reported_mastery: float = Field(..., ge=0.0, le=1.0)
    note: str = Field(..., min_length=2, max_length=300)


class MemoryIn(BaseModel):
    memory_type: Literal["episodic", "semantic", "preference", "hypothesis"] = "preference"
    content: str = Field(..., min_length=2, max_length=500)
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)


class RecommendationResponseIn(BaseModel):
    response: Literal["accepted", "skipped", "deferred"]


@router.get("/learners/{learner_id}/skills")
def learner_skill_map(learner_id: str) -> dict[str, Any]:
    return {"learner_id": learner_id, "skills": get_learner_skill_map(learner_id)}


@router.post("/learners/{learner_id}/corrections")
def submit_skill_correction(learner_id: str, payload: SkillCorrectionIn) -> dict[str, Any]:
    return apply_learner_correction(learner_id, payload.skill_id, payload.reported_mastery, payload.note)


@router.post("/learners/{learner_id}/memories", status_code=201)
def create_learner_memory(learner_id: str, payload: MemoryIn) -> dict[str, Any]:
    return add_learner_memory(learner_id, payload.memory_type, payload.content, payload.confidence)


@router.get("/learners/{learner_id}/diagnostic")
def get_adaptive_diagnostic(learner_id: str) -> dict[str, Any]:
    return select_diagnostic_task(learner_id)


@router.get("/learners/{learner_id}/gaps")
def get_detected_gaps(learner_id: str) -> dict[str, Any]:
    return {"learner_id": learner_id, "gaps": detect_learner_gaps(learner_id)}


@router.post("/learners/{learner_id}/recommend")
def get_next_recommendation(learner_id: str) -> dict[str, Any]:
    return recommend_next_activity(learner_id)


@router.post("/recommendations/{rec_id}/respond")
def update_recommendation_response(rec_id: str, payload: RecommendationResponseIn) -> dict[str, Any]:
    try:
        return respond_to_recommendation(rec_id, payload.response)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
