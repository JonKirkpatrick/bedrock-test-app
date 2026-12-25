"""FastAPI application factory and starter endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import Receive, Scope, Send

from bedrock.config import Settings
from bedrock.runtime_resources import frontend_directory


class _FrontendAssets:
    """Delegate static requests to resources acquired for the active lifespan."""

    def __init__(self) -> None:
        self._application: StaticFiles | None = None

    def start(self, directory: Path) -> None:
        self._application = StaticFiles(directory=directory)

    def stop(self) -> None:
        self._application = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        application = self._application
        if application is None:
            raise RuntimeError("Frontend assets are unavailable outside application lifespan")
        await application(scope, receive, send)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the application without materializing frontend resources."""
    settings = settings or Settings.from_environment()
    frontend_path: Path | None = None
    assets = _FrontendAssets()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        nonlocal frontend_path
        with frontend_directory() as directory:
            frontend_path = directory
            try:
                assets.start(directory / "assets")
                yield
            finally:
                assets.stop()
                frontend_path = None

    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)
    app.state.settings = settings

    @app.get("/api/health", tags=["system"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "application": settings.app_id}

    @app.get("/api/identity", tags=["system"])
    async def identity() -> dict[str, str]:
        return {
            "name": settings.identity.name,
            "id": settings.identity.app_id,
            "description": settings.identity.description,
        }

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        if frontend_path is None:
            raise HTTPException(status_code=503, detail="Frontend is not running")
        return FileResponse(frontend_path / "index.html")

    app.mount("/assets", assets, name="assets")
    return app


app = create_app()
