from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.db.database import db_session
from app.modules.agent_runtime import (
    promote_artifact_lifecycle,
    propose_and_validate_bridge_exercise,
    run_tutor_agent,
)
from app.modules.evolution_and_expansion import (
    create_experiment,
    encode_target_notes_to_smf,
    evaluate_or_rollback_experiment,
    generate_creative_prompt,
    log_teaching_intervention,
    record_gap,
    summarize_teaching_strategies,
)

router = APIRouter(prefix="/api/v1", tags=["Phases 7–11: AI Tutor, Validation, Evolution & Creative MIDI"])


class TutorAskIn(BaseModel):
    learner_id: str
    question: str = Field(..., min_length=2, max_length=600)
    focus_skill_id: str | None = None


class BridgeExerciseProposalIn(BaseModel):
    target_skill_id: str
    title: str
    tempo_bpm: int = Field(default=66, ge=30, le=240)
    target_notes: list[dict[str, Any]]
    instructions: str


class PromoteArtifactIn(BaseModel):
    new_state: str


class GapIn(BaseModel):
    learner_id: str | None = None
    gap_type: str
    skill_id: str | None = None
    description: str
    evidence_summary: str = ""


class ExperimentCreateIn(BaseModel):
    hypothesis: str
    strategy_name: str
    baseline_config: dict[str, Any] = Field(default_factory=dict)
    variant_config: dict[str, Any] = Field(default_factory=dict)
    metric_name: str = "combined_score"


class ExperimentEvaluateIn(BaseModel):
    baseline_value: float
    variant_value: float
    force_rollback: bool = False


class InterventionIn(BaseModel):
    learner_id: str
    skill_id: str
    teaching_method: str
    immediate_score: float = Field(..., ge=0.0, le=1.0)
    retention_score: float | None = Field(default=None, ge=0.0, le=1.0)
    transfer_score: float | None = Field(default=None, ge=0.0, le=1.0)
    context: dict[str, Any] = Field(default_factory=dict)
    learner_feedback: str = ""


                   
@router.post("/agents/tutor")
def ask_tutor(payload: TutorAskIn) -> dict[str, Any]:
    return run_tutor_agent(payload.learner_id, payload.question, payload.focus_skill_id)


                                                           
@router.post("/generation/bridge-exercise", status_code=201)
def create_bridge_proposal(payload: BridgeExerciseProposalIn) -> dict[str, Any]:
    return propose_and_validate_bridge_exercise(
        target_skill_id=payload.target_skill_id,
        title=payload.title,
        tempo_bpm=payload.tempo_bpm,
        target_notes=payload.target_notes,
        instructions=payload.instructions,
    )


@router.post("/generation/artifacts/{artifact_id}/promote")
def promote_artifact(artifact_id: str, payload: PromoteArtifactIn) -> dict[str, Any]:
    try:
        return promote_artifact_lifecycle(artifact_id, payload.new_state)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


                                             
@router.post("/evolution/gaps", status_code=201)
def add_gap_item(payload: GapIn) -> dict[str, Any]:
    return record_gap(payload.learner_id, payload.gap_type, payload.skill_id, payload.description, payload.evidence_summary)


@router.post("/evolution/experiments", status_code=201)
def start_experiment(payload: ExperimentCreateIn) -> dict[str, Any]:
    return create_experiment(
        payload.hypothesis, payload.strategy_name, payload.baseline_config, payload.variant_config, payload.metric_name
    )


@router.post("/evolution/experiments/{exp_id}/evaluate")
def evaluate_experiment(exp_id: str, payload: ExperimentEvaluateIn) -> dict[str, Any]:
    try:
        return evaluate_or_rollback_experiment(exp_id, payload.baseline_value, payload.variant_value, payload.force_rollback)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


                                                    
@router.post("/coevolution/interventions", status_code=201)
def record_intervention(payload: InterventionIn) -> dict[str, Any]:
    return log_teaching_intervention(
        learner_id=payload.learner_id,
        skill_id=payload.skill_id,
        teaching_method=payload.teaching_method,
        immediate_score=payload.immediate_score,
        retention_score=payload.retention_score,
        transfer_score=payload.transfer_score,
        context=payload.context,
        learner_feedback=payload.learner_feedback,
    )


@router.get("/coevolution/learners/{learner_id}/strategies")
def get_strategy_summary(learner_id: str) -> dict[str, Any]:
    return {"learner_id": learner_id, "strategies": summarize_teaching_strategies(learner_id)}


                                                              
@router.get("/creative/prompt")
def get_creative_studio_prompt(key: str = Query(default="C Major")) -> dict[str, Any]:
    return generate_creative_prompt(key)


@router.get("/creative/exercises/{exercise_id}/midi")
def export_exercise_midi(exercise_id: str) -> Response:
    with db_session() as conn:
        row = conn.execute("SELECT code, tempo_bpm, target_notes_json FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Exercise not found")
    smf_bytes = encode_target_notes_to_smf(json.loads(row["target_notes_json"]), tempo_bpm=int(row["tempo_bpm"]))
    return Response(
        content=smf_bytes,
        media_type="audio/midi",
        headers={"Content-Disposition": f'attachment; filename="{row["code"].lower()}.mid"'},
    )
