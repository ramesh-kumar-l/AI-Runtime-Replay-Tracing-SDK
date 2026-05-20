"""FastAPI application factory for the Replay API server."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api_server.config import ServerConfig
from api_server.routers.health import router as health_router
from api_server.routers.replay_router import router as replay_router
from api_server.routers.spans import router as spans_router
from api_server.routers.traces import router as traces_router
from replay.metrics.collector import MetricsCollector
from replay.metrics.router import create_metrics_router
from replay.storage.sqlite import SQLiteBackend


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    cfg: ServerConfig = app.state.config
    storage = SQLiteBackend(cfg.db_path)
    await storage.initialize()
    app.state.storage = storage
    yield
    await storage.close()


def create_app(config: ServerConfig | None = None) -> FastAPI:
    cfg = config or ServerConfig()
    app = FastAPI(
        title="Replay API",
        description="AI Runtime Replay + Tracing SDK — HTTP API",
        version="0.2.0",
        lifespan=lifespan,
    )
    app.state.config = cfg

    # Prometheus metrics collector — attached to app state so routers can reach it
    collector = MetricsCollector(service_name=cfg.service_name)
    app.state.metrics_collector = collector

    app.include_router(health_router)
    app.include_router(traces_router)
    app.include_router(spans_router)
    app.include_router(replay_router)
    app.include_router(create_metrics_router(collector))

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    cfg = ServerConfig()
    uvicorn.run("api_server.main:app", host=cfg.host, port=cfg.port, reload=cfg.debug)
