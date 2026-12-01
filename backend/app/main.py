from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import APP_NAME, APP_VERSION
from app.db.database import init_db
from app.modules.content_seed import seed_initial_content
from app.routers import agents_evolution, ai_tools, content, health, intelligence, sessions


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    seed_initial_content()
    yield


def create_app() -> FastAPI:
    init_db()
    seed_initial_content()
    app = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        description="Modular monolith backend for Piano Learning Intelligence (Phases 0–11).",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router)
    app.include_router(sessions.router)
    app.include_router(content.router)
    app.include_router(intelligence.router)
    app.include_router(agents_evolution.router)
    app.include_router(ai_tools.router)
    return app


app = create_app()
