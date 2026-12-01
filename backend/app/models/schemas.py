from typing import Any, Literal
from pydantic import BaseModel, Field


                                                                       
                                   
                                                                       
class HealthResponse(BaseModel):
    status: str
    app_version: str
    database: str
    phases_enabled: list[str]


class LearnerCreate(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=100)
    goals: list[str] = Field(default_factory=list)
    preferences: dict[str, Any] = Field(default_factory=dict)


class LearnerOut(BaseModel):
    id: str
    display_name: str
    goals: list[str]
    preferences: dict[str, Any]
    created_at: str
    updated_at: str


                                                                       
                                                               
                                                                       
class MidiEventIn(BaseModel):
    timestamp_ms: int = Field(..., ge=0)
    status_byte: int = Field(default=0x90, ge=0, le=255)
    note_midi: int = Field(..., ge=0, le=127)
    velocity: int = Field(..., ge=0, le=127)
    channel: int = Field(default=0, ge=0, le=15)
    event_type: Literal["note_on", "note_off", "control_change"] = "note_on"


class SessionCreate(BaseModel):
    learner_id: str
    exercise_id: str
    source_device: str = "virtual_keyboard"
    tempo_bpm: int = Field(default=72, ge=30, le=240)


class SessionOut(BaseModel):
    id: str
    learner_id: str
    exercise_id: str
    started_at: str
    completed_at: str | None = None
    source_device: str
    tempo_bpm: int
    status: str


class MidiEventsBatchIn(BaseModel):
    events: list[MidiEventIn]


class PerformanceAnalysisOut(BaseModel):
    id: str
    session_id: str
    exercise_id: str
    analysis_version: str
    note_accuracy: float
    timing_accuracy: float
    avg_timing_offset_ms: float
    missed_notes: list[int]
    extra_notes: list[int]
    aligned_notes: list[dict[str, Any]]
    summary_feedback: str
    confidence: float
    created_at: str


                                                                       
                                                  
                                                                       
class TargetNote(BaseModel):
    midi: int = Field(..., ge=21, le=108)
    beat: float = Field(..., ge=0.0)
    duration_beats: float = Field(default=1.0, gt=0.0)
    hand: Literal["right", "left", "both"] = "right"


class ExerciseCreate(BaseModel):
    lesson_id: str | None = None
    code: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=120)
    exercise_type: Literal["note_drill", "scale", "rhythm", "chord", "phrase"]
    difficulty: int = Field(default=1, ge=1, le=10)
    tempo_bpm: int = Field(default=72, ge=30, le=240)
    time_signature: str = "4/4"
    target_notes: list[TargetNote]
    skill_ids: list[str] = Field(default_factory=list)
    instructions: str
    scoring_rules: dict[str, Any] = Field(default_factory=lambda: {"timing_tolerance_ms": 180, "chord_window_ms": 90})
    version: str = "1.0.0"
    status: Literal["draft", "validated", "published", "retired"] = "draft"


class ExerciseVersionCreate(BaseModel):
    new_version: str = Field(..., min_length=3, max_length=32)
    title: str | None = None
    tempo_bpm: int | None = Field(default=None, ge=30, le=240)
    instructions: str | None = None
    target_notes: list[TargetNote] | None = None
    scoring_rules: dict[str, Any] | None = None
    status: Literal["draft", "validated", "published", "retired"] = "published"
