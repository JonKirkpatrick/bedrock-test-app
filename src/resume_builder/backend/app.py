"""FastAPI application factory, system endpoints, and Resume-Builder routes."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import Receive, Scope, Send

from resume_builder.config import Settings
from resume_builder.paths import AppPaths
from resume_builder.resume.content import (
    ResumePaths,
    bucket_fingerprint,
    clear_build_directory,
    load_resume_content,
    resolve_company_save_dir,
    resolve_content_dir,
    sanitize_slug,
)
from resume_builder.resume.matching import gap_report, match_posting
from resume_builder.resume.models import (
    BuildRequest,
    GapRequest,
    MatchRequest,
    SaveRequest,
)
from resume_builder.resume.rendering import (
    PdfBuildError,
    compile_pdf,
    default_output_name,
    render_latex,
)
from resume_builder.runtime_resources import resources_directory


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
    """Create the application without materializing runtime resources."""
    settings = settings or Settings.from_environment()
    app_paths = AppPaths.for_app(settings.app_name, settings.app_id)
    frontend_path: Path | None = None
    resume_paths: ResumePaths | None = None
    assets = _FrontendAssets()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        nonlocal frontend_path, resume_paths
        with resources_directory() as resource_root:
            frontend_path = resource_root / "frontend"
            content_dir = resolve_content_dir(
                app_paths, resource_root / "examples" / "starter"
            )
            resume_paths = ResumePaths(
                content=content_dir,
                build=app_paths.cache / "resume-build",
                saved=app_paths.data / "saved-resumes",
            )
            load_resume_content(resume_paths)
            clear_build_directory(resume_paths.build)
            assets.start(frontend_path / "assets")
            try:
                yield
            finally:
                assets.stop()
                clear_build_directory(resume_paths.build)
                resume_paths = None
                frontend_path = None

    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)
    app.state.settings = settings
    app.state.paths = app_paths

    def active_paths() -> ResumePaths:
        if resume_paths is None:
            raise HTTPException(status_code=503, detail="Resume content is not running")
        return resume_paths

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

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def index() -> HTMLResponse:
        if frontend_path is None:
            raise HTTPException(status_code=503, detail="Frontend is not running")
        _, profile = load_resume_content(active_paths())
        html = (frontend_path / "index.html").read_text(encoding="utf-8")
        return HTMLResponse(
            html.replace("__DEFAULT_OUTPUT_NAME__", default_output_name(profile))
        )

    @app.get("/api/bucket", tags=["resume"])
    def get_bucket() -> dict[str, object]:
        bucket, _ = load_resume_content(active_paths())
        return bucket

    @app.post("/api/match", tags=["resume"])
    def match(request: MatchRequest, debug: bool = False) -> dict[str, object]:
        bucket, _ = load_resume_content(active_paths())
        return match_posting(bucket, request, debug=debug)

    @app.get("/api/bucket-fingerprint", tags=["resume"])
    def get_bucket_fingerprint() -> dict[str, str]:
        return {"bucket_fingerprint": bucket_fingerprint(active_paths())}

    @app.post("/api/gaps", tags=["resume"])
    def gaps(request: GapRequest) -> dict[str, object]:
        bucket, _ = load_resume_content(active_paths())
        return gap_report(bucket, request)

    @app.post("/api/save", tags=["resume"])
    def save_resume(request: SaveRequest) -> dict[str, object]:
        paths = active_paths()
        bucket, profile = load_resume_content(paths)
        target_dir = resolve_company_save_dir(paths.saved, request.company)
        target_dir.mkdir(parents=True, exist_ok=True)

        default_stem = default_output_name(profile)
        raw_stem = request.filename or request.output_name or default_stem
        safe_stem = sanitize_slug(raw_stem, default_stem)
        tex_path = target_dir / f"{safe_stem}.tex"
        json_path = target_dir / f"{safe_stem}.json"
        tex_path.write_text(render_latex(profile, bucket, request), encoding="utf-8")

        fingerprint = bucket_fingerprint(paths)
        payload = {
            "bucket_fingerprint": fingerprint,
            "saved_at": datetime.now(UTC).isoformat(),
            "company": request.company,
            "selection": {
                "summary_id": request.summary_id,
                "section_ids": request.section_ids,
                "entry_ids": request.entry_ids,
                "bullet_ids": request.bullet_ids,
                "paper_tint": request.paper_tint,
                "output_name": safe_stem,
            },
        }
        json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return {
            "ok": True,
            "company_folder": target_dir.name,
            "tex_path": str(tex_path),
            "json_path": str(json_path),
            "bucket_fingerprint": fingerprint,
        }

    @app.post("/api/build", tags=["resume"])
    def build_resume(request: BuildRequest) -> dict[str, object]:
        paths = active_paths()
        bucket, profile = load_resume_content(paths)
        paths.build.mkdir(parents=True, exist_ok=True)
        default_stem = default_output_name(profile)
        safe_stem = sanitize_slug(request.output_name, default_stem)
        tex_path = paths.build / f"{safe_stem}.tex"
        tex_path.write_text(render_latex(profile, bucket, request), encoding="utf-8")
        try:
            _, page_count = compile_pdf(tex_path, paths.build)
        except PdfBuildError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return {
            "ok": True,
            "pdf_url": f"/build/{safe_stem}.pdf",
            "tex_path": str(tex_path),
            "pages": page_count,
        }

    @app.get("/build/{filename}", tags=["resume"])
    def get_built_pdf(filename: str) -> FileResponse:
        paths = active_paths()
        if Path(filename).name != filename:
            raise HTTPException(status_code=404, detail="PDF not found")
        target = paths.build / filename
        if not target.is_file():
            raise HTTPException(status_code=404, detail="PDF not found")
        return FileResponse(target, media_type="application/pdf")

    app.mount("/assets", assets, name="assets")
    return app


app = create_app()
