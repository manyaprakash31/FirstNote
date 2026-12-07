import re
import secrets

from fastapi import Request, Response

from app.config import settings

SESSION_COOKIE_NAME = "firstnote_sid"
_VALID_SID_RE = re.compile(r"^[A-Za-z0-9_\-]{16,64}$")


def get_session_id(request: Request, response: Response) -> str:
    """Return an isolated per-visitor session ID from an HttpOnly cookie, issuing one if absent."""
    cached = getattr(request.state, "firstnote_sid", None)
    if isinstance(cached, str) and _VALID_SID_RE.match(cached):
        return cached

    raw = request.cookies.get(SESSION_COOKIE_NAME, "")
    if raw and _VALID_SID_RE.match(raw):
        request.state.firstnote_sid = raw
        return raw

    new_sid = secrets.token_urlsafe(24)
    request.state.firstnote_sid = new_sid
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=new_sid,
        httponly=True,
        samesite="lax",
        path="/",
        secure=settings.cookie_secure,
        max_age=60 * 60 * 24 * 7,
    )
    return new_sid
