from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import drafts, matches, outreach, profile, startups
from app.config import settings
from app.schemas import SystemConfigResponse
from app.session import get_session_id

app = FastAPI(
    title="FirstNote API",
    version="0.2.0",
    description="Cold-outreach workspace for job seekers targeting founders of Indian startups.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type"],
)

app.include_router(profile.router)
app.include_router(startups.router)
app.include_router(matches.router)
app.include_router(drafts.router)
app.include_router(outreach.router)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/config", response_model=SystemConfigResponse)
def get_system_config(_session_id: str = Depends(get_session_id)) -> SystemConfigResponse:
    is_smtp = settings.delivery_mode == "smtp"
    return SystemConfigResponse(
        delivery_mode=settings.delivery_mode,
        test_inbox_address=settings.test_inbox_address,
        mailpit_url=settings.mailpit_url if is_smtp else "",
        smtp_host=settings.smtp_host if is_smtp else "",
        smtp_port=settings.smtp_port if is_smtp else 0,
        delivery_mode_notice=(
            "Test sends deliver exclusively to the server-configured local Mailpit inbox. "
            "Real-founder email delivery and bulk sending are disabled."
            if is_smtp
            else "Public preview mode: test sends generate an immutable read-only receipt without sending external email. Mailpit is disabled."
        ),
        session_notice=(
            "Isolated browser session: your profile, drafts, and test-send receipts are scoped "
            "to this session and persist in SQLite across server restarts."
        ),
    )


def _locate_frontend_dist() -> Path | None:
    candidates = [
        Path(__file__).resolve().parents[2] / "frontend" / "dist",
        Path(__file__).resolve().parents[1] / "frontend_dist",
        Path("/app/frontend/dist"),
    ]
    for path in candidates:
        if path.is_dir() and (path / "index.html").is_file():
            return path
    return None


_frontend_dist = _locate_frontend_dist()
if _frontend_dist is not None:
    assets_dir = _frontend_dist / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        return FileResponse(str(_frontend_dist / "index.html"))
