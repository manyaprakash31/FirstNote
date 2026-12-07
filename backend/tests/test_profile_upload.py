import io
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.config import settings
from tests.conftest import make_blank_pdf, make_encrypted_pdf, make_text_pdf


def make_multipage_pdf(pages: int) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_manual_profile_draft_vs_confirmed_and_stale_guard(client: TestClient) -> None:
    # Seeded Aarav Kulkarni is confirmed v1
    initial = client.get("/api/profile").json()
    assert initial["confirmed"] is True
    assert initial["confirmed_version"] == 1
    assert initial["has_pending_draft"] is False

    # Saving an unconfirmed draft preserves v1 confirmed profile for Discover
    draft_resp = client.put(
        "/api/profile",
        json={
            "full_name": "Meera Iyer",
            "headline": "Backend Systems Engineer",
            "target_role": "Backend Engineer",
            "education": ["IIT Madras"],
            "employers": ["Freshworks"],
            "skills": ["Python", "PostgreSQL", "API Design"],
            "interests": ["DevTools"],
            "confirmed": False,
        },
    )
    assert draft_resp.status_code == 200
    d_body = draft_resp.json()
    assert d_body["has_pending_draft"] is True
    assert d_body["confirmed_version"] == 1
    assert d_body["confirmed_profile"]["full_name"] == "Aarav Kulkarni"

    # Discover still ranks using Aarav Kulkarni (v1) until confirmed
    matches_pending = client.get("/api/matches").json()
    assert matches_pending["profile_confirmed"] is True
    assert matches_pending["confirmed_version"] == 1
    assert matches_pending["confirmed_profile_name"] == "Aarav Kulkarni"
    assert matches_pending["has_pending_draft"] is True

    # Confirming Meera Iyer advances to v2 and removes IIT Bombay / Gojek from matches and drafts
    confirm_resp = client.put(
        "/api/profile",
        json={
            "full_name": "Meera Iyer",
            "headline": "Backend Systems Engineer",
            "target_role": "Backend Engineer",
            "education": ["NIT Surathkal"],
            "employers": ["Zoho"],
            "skills": ["Python", "PostgreSQL", "API Design"],
            "interests": ["Fintech Infrastructure"],
            "confirmed": True,
        },
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["confirmed_version"] == 2
    assert confirm_resp.json()["has_pending_draft"] is False

    matches_v2 = client.get("/api/matches").json()
    assert matches_v2["confirmed_version"] == 2
    assert matches_v2["confirmed_profile_name"] == "Meera Iyer"
    for item in matches_v2["matches"]:
        assert not any("IIT Bombay" in t for t in item["breakdown"]["shared_background"]["matched_terms"])
        assert not any("Gojek" in t for t in item["breakdown"]["shared_background"]["matched_terms"])

    # Generate email for Composio (IIT Bombay founder) -> must NOT claim Aarav's IIT Bombay/Gojek
    composio = next(m for m in matches_v2["matches"] if m["startup"]["name"] == "Composio")
    gen = client.post(
        "/api/drafts/generate", json={"founder_id": composio["founder"]["id"]}
    ).json()
    assert "IIT Bombay" not in gen["body"]
    assert "Gojek" not in gen["body"]
    assert "Meera Iyer" in gen["body"]


def test_valid_and_two_column_pdf_upload_drops_file(client: TestClient) -> None:
    pdf_bytes = make_text_pdf(
        [
            "Riya Sharma | Senior Backend Engineer",
            "Education",
            "IIT Delhi - B.Tech Computer Science",
            "Skills",
            "Python, OpenTelemetry, PostgreSQL",
        ]
    )
    resp = client.post(
        "/api/profile/upload",
        files={"file": ("riya_cv.pdf", pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 200
    data = resp.json()
    profile = data["profile"]
    assert profile["full_name"] == "Riya Sharma"
    assert profile["has_pending_draft"] is True
    assert profile["confirmed_version"] == 1
    assert profile["confirmed_profile"]["full_name"] == "Aarav Kulkarni"
    assert profile["source_type"] == "pdf_upload"
    assert any("IIT Delhi" in item for item in profile["education"])
    assert "Python" in profile["skills"]
    assert "OpenTelemetry" in profile["skills"]
    assert not (Path("uploads") / "riya_cv.pdf").exists()


def test_failed_uploads_preserve_existing_form_and_confirmed_profile(client: TestClient) -> None:
    # Save a pending manual edit first
    client.put(
        "/api/profile",
        json={
            "full_name": "Pending User",
            "headline": "Systems Engineer",
            "target_role": "Systems Engineer",
            "education": ["NIT Trichy"],
            "employers": [],
            "skills": ["Rust", "Python"],
            "interests": ["Observability"],
            "confirmed": False,
        },
    )

    # 1. Non-PDF bytes
    non_pdf = client.post(
        "/api/profile/upload",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert non_pdf.status_code == 400
    assert non_pdf.json()["detail"]["code"] == "invalid_file_type"

    # 2. Scanned / empty-text PDF
    scanned = client.post(
        "/api/profile/upload",
        files={"file": ("scanned.pdf", make_blank_pdf(), "application/pdf")},
    )
    assert scanned.status_code == 422
    assert scanned.json()["detail"]["code"] == "scanned_pdf"

    # 3. Malformed PDF
    malformed = client.post(
        "/api/profile/upload",
        files={"file": ("broken.pdf", b"%PDF-1.4\n%%corrupted-body", "application/pdf")},
    )
    assert malformed.status_code == 400
    assert malformed.json()["detail"]["code"] == "malformed_pdf"

    # 4. Password-protected PDF
    encrypted = client.post(
        "/api/profile/upload",
        files={
            "file": ("locked.pdf", make_encrypted_pdf(["Locked CV content"]), "application/pdf")
        },
    )
    assert encrypted.status_code == 400
    assert encrypted.json()["detail"]["code"] == "password_protected"

    # 5. Oversized PDF
    oversized_bytes = b"%PDF-1.4\n" + (b"0" * (settings.max_upload_bytes + 10))
    oversized = client.post(
        "/api/profile/upload",
        files={"file": ("huge.pdf", oversized_bytes, "application/pdf")},
    )
    assert oversized.status_code == 413
    assert oversized.json()["detail"]["code"] == "oversized_pdf"

    # 6. Over-page-limit PDF (> 10 pages)
    over_pages = client.post(
        "/api/profile/upload",
        files={"file": ("long.pdf", make_multipage_pdf(11), "application/pdf")},
    )
    assert over_pages.status_code == 400
    assert over_pages.json()["detail"]["code"] == "too_many_pages"

    # Existing pending draft and confirmed profile are completely untouched!
    after = client.get("/api/profile").json()
    assert after["full_name"] == "Pending User"
    assert after["confirmed_profile"]["full_name"] == "Aarav Kulkarni"
