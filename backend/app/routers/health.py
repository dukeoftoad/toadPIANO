from fastapi import APIRouter

from app.config import APP_VERSION
from app.db.database import db_session
from app.models.schemas import HealthResponse

router = APIRouter(prefix="/api/v1", tags=["Phase 1: Health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    with db_session() as conn:
        conn.execute("SELECT 1").fetchone()
    return HealthResponse(
        status="ok",
        app_version=APP_VERSION,
        database="sqlite_wal_connected",
        phases_enabled=[
            "phase_0_docs",
            "phase_1_skeleton",
            "phase_2_midi_core",
            "phase_3_content_foundation",
            "phase_4_learner_model",
            "phase_5_assessment_discovery",
            "phase_6_adaptive_learning",
            "phase_7_ai_tutor_agents",
            "phase_8_content_validation",
            "phase_9_research_evolution",
            "phase_10_coevolution",
            "phase_11_creative_midi_export",
        ],
    )
