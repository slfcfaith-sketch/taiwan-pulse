"""Taiwan Pulse FastAPI 應用程式進入點。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.config import settings
from app.db.base import init_db
from app.scheduler import scheduler_manager


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    init_db()
    if settings.scheduler_enabled:
        scheduler_manager.start()
    try:
        yield
    finally:
        if settings.scheduler_enabled:
            scheduler_manager.shutdown()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Taiwan Pulse（台灣即時玩樂雷達）API",
        version="0.3.0",
        description="全台灣市集、臨時活動、風景景點、親子飯店與小吃美食自動化探索 API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins + ["http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)
    return app


app = create_app()
