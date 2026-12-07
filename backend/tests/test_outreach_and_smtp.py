import smtplib
import threading
import time
import uuid

from fastapi.testclient import TestClient

from app.config import settings
from app.services import mailer


def _create_draft(client: TestClient) -> tuple[int, int, str, str]:
    founder_id = client.get("/api/matches").json()["matches"][0]["founder"]["id"]
    resp = client.post("/api/drafts/generate", json={"founder_id": founder_id})
    assert resp.status_code == 200
    data = resp.json()
    return founder_id, data["outreach_id"], data["subject"], data["body"]


def test_test_send_exact_review_match_and_immutable_snapshot(
    client: TestClient, monkeypatch
) -> None:
    founder_id, outreach_id, subject, body = _create_draft(client)
    sent_messages: list[tuple[str, str, str]] = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=5.0):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def send_message(self, msg):
            sent_messages.append((msg["To"], msg["Subject"], msg.get_content()))
            return {}

    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)

    # Stale reviewed subject/body mismatch is rejected (409)
    stale_review = client.post(
        f"/api/outreach/{outreach_id}/test-send",
        json={
            "confirmed_review": True,
            "idempotency_key": str(uuid.uuid4()),
            "reviewed_subject": "Different subject",
            "reviewed_body": body,
        },
    )
    assert stale_review.status_code == 409

    # Missing confirmation rejected
    unconfirmed = client.post(
        f"/api/outreach/{outreach_id}/test-send",
        json={
            "confirmed_review": False,
            "idempotency_key": str(uuid.uuid4()),
            "reviewed_subject": subject,
            "reviewed_body": body,
        },
    )
    assert unconfirmed.status_code == 400

    # Extra unknown delivery fields cannot override server-side test inbox
    key = str(uuid.uuid4())
    ok = client.post(
        f"/api/outreach/{outreach_id}/test-send",
        json={
            "confirmed_review": True,
            "idempotency_key": key,
            "reviewed_subject": subject,
            "reviewed_body": body,
            "to_email": "real.founder@startup.in",
        },
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["status"] == "test_sent"
    assert data["delivery_target"] == settings.test_inbox_address
    assert data["sent_at"] is not None
    assert data["sent_at"].endswith("Z") or data["sent_at"].endswith("+00:00")
    assert data["message_id"].startswith("<firstnote-")
    assert "Local Mailpit SMTP" in data["transport_label"]
    assert len(sent_messages) == 1
    assert sent_messages[0][0] == settings.test_inbox_address
    assert sent_messages[0][1] == subject

    # Reopening founder does NOT auto-create a new draft; sent snapshot stays immutable
    missing_draft = client.get(f"/api/drafts/founder/{founder_id}")
    assert missing_draft.status_code == 200
    assert missing_draft.json()["draft"] is None

    # Creating a new draft for the same founder leaves the sent snapshot intact in Track
    new_draft = client.post("/api/drafts/generate", json={"founder_id": founder_id})
    assert new_draft.status_code == 200
    assert new_draft.json()["outreach_id"] != outreach_id

    outreach_list = client.get("/api/outreach").json()
    assert len(outreach_list) == 2
    sent_row = next(r for r in outreach_list if r["id"] == outreach_id)
    assert sent_row["status"] == "test_sent"
    assert sent_row["subject"] == subject

    # Manual outcome and notes update
    patch_resp = client.patch(
        f"/api/outreach/{outreach_id}",
        json={"outcome": "Ready for Manual Send", "notes": "Reviewed copy and timing."},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["outcome"] == "Ready for Manual Send"
    assert patch_resp.json()["notes"] == "Reviewed copy and timing."


def test_concurrent_send_attempts_deliver_once(client: TestClient, monkeypatch) -> None:
    _, outreach_id, subject, body = _create_draft(client)
    send_count = 0
    send_lock = threading.Lock()

    class SlowSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def send_message(self, msg):
            nonlocal send_count
            time.sleep(0.15)
            with send_lock:
                send_count += 1
            return {}

    monkeypatch.setattr(mailer.smtplib, "SMTP", SlowSMTP)

    results: list[int] = []

    def fire_request() -> None:
        resp = client.post(
            f"/api/outreach/{outreach_id}/test-send",
            json={
                "confirmed_review": True,
                "idempotency_key": str(uuid.uuid4()),
                "reviewed_subject": subject,
                "reviewed_body": body,
            },
        )
        results.append(resp.status_code)

    t1 = threading.Thread(target=fire_request)
    t2 = threading.Thread(target=fire_request)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert sorted(results) == [200, 409]
    assert send_count == 1


def test_rejected_send_marks_failed(client: TestClient, monkeypatch) -> None:
    _, outreach_id, subject, body = _create_draft(client)

    class RejectingSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def send_message(self, msg):
            raise smtplib.SMTPRecipientsRefused({settings.test_inbox_address: (550, b"Rejected")})

    monkeypatch.setattr(mailer.smtplib, "SMTP", RejectingSMTP)

    resp = client.post(
        f"/api/outreach/{outreach_id}/test-send",
        json={
            "confirmed_review": True,
            "idempotency_key": str(uuid.uuid4()),
            "reviewed_subject": subject,
            "reviewed_body": body,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "failed"
    assert data["sent_at"] is None


def test_delivery_timeout_marks_uncertain_without_auto_retry(
    client: TestClient, monkeypatch
) -> None:
    _, outreach_id, subject, body = _create_draft(client)
    attempt_count = 0

    class TimeoutSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def send_message(self, msg):
            nonlocal attempt_count
            attempt_count += 1
            raise TimeoutError("timed out waiting for DATA response")

    monkeypatch.setattr(mailer.smtplib, "SMTP", TimeoutSMTP)

    resp = client.post(
        f"/api/outreach/{outreach_id}/test-send",
        json={
            "confirmed_review": True,
            "idempotency_key": str(uuid.uuid4()),
            "reviewed_subject": subject,
            "reviewed_body": body,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "delivery_uncertain"
    assert data["sent_at"] is None
    assert attempt_count == 1

    # Subsequent send attempt on delivery_uncertain record is refused
    retry_resp = client.post(
        f"/api/outreach/{outreach_id}/test-send",
        json={
            "confirmed_review": True,
            "idempotency_key": str(uuid.uuid4()),
            "reviewed_subject": subject,
            "reviewed_body": body,
        },
    )
    assert retry_resp.status_code == 409
    assert attempt_count == 1


def test_session_isolation_and_receipt_only_mode(session_factory, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from app.database import get_db
    from app.main import app

    def _override_get_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(settings, "delivery_mode", "receipt_only")

    try:
        with TestClient(app) as client_a, TestClient(app) as client_b:
            # Session A loads sample, confirms, drafts, and creates a receipt-only test send
            cfg_a = client_a.get("/api/config").json()
            assert cfg_a["delivery_mode"] == "receipt_only"
            assert cfg_a["mailpit_url"] == ""

            client_a.post("/api/profile/sample?confirm=true")
            founder_id = client_a.get("/api/matches").json()["matches"][0]["founder"]["id"]
            draft_a = client_a.post("/api/drafts/generate", json={"founder_id": founder_id}).json()
            sent_a = client_a.post(
                f"/api/outreach/{draft_a['outreach_id']}/test-send",
                json={
                    "confirmed_review": True,
                    "idempotency_key": str(uuid.uuid4()),
                    "reviewed_subject": draft_a["subject"],
                    "reviewed_body": draft_a["body"],
                },
            ).json()
            assert sent_a["status"] == "test_sent"
            assert "Isolated Preview Receipt" in sent_a["transport_label"]

            # Session B is completely isolated from Session A
            assert client_b.get("/api/profile").json() is None
            matches_b = client_b.get("/api/matches").json()
            assert matches_b["profile_confirmed"] is False
            assert matches_b["matches"] == []
            assert client_b.get("/api/outreach").json() == []

            # Session B cannot mutate or read Session A's outreach record
            forbidden_patch = client_b.patch(
                f"/api/outreach/{draft_a['outreach_id']}",
                json={"outcome": "Tampered", "notes": "Should fail"},
            )
            assert forbidden_patch.status_code == 404

            # Session A reset deletes only Session A's data
            assert client_a.post("/api/session/reset").json()["reset"] is True
            assert client_a.get("/api/profile").json() is None
            assert client_a.get("/api/outreach").json() == []
    finally:
        app.dependency_overrides.clear()
