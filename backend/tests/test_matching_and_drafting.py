from fastapi.testclient import TestClient


def test_deterministic_ranking_provenance_and_fintech_accuracy(client: TestClient) -> None:
    # Seeded demo profile (interests: AI Infrastructure, DevTools, Observability)
    resp = client.get("/api/matches")
    assert resp.status_code == 200
    data = resp.json()
    assert data["verified_startup_count"] == 14
    matches = data["matches"]
    assert len(matches) == 14

    # Ensure FinBox & smallcase (Fintech) do NOT falsely match "AI Infrastructure"
    finbox = next(m for m in matches if m["startup"]["name"] == "FinBox")
    smallcase = next(m for m in matches if m["startup"]["name"] == "smallcase")
    assert finbox["breakdown"]["sector"]["score"] == 0
    assert "AI Infrastructure" not in finbox["why_match"]
    assert smallcase["breakdown"]["sector"]["score"] == 0
    assert "AI Infrastructure" not in smallcase["why_match"]

    scores = [m["total_score"] for m in matches]
    assert scores == sorted(scores, reverse=True)

    # Traceable breakdown sums to total_score
    for item in matches:
        b = item["breakdown"]
        assert (
            b["sector"]["score"] + b["skill_role"]["score"] + b["shared_background"]["score"]
            == item["total_score"]
        )

    # Weak overlap with unrelated profile surfaces honest company-interest angle
    client.put(
        "/api/profile",
        json={
            "full_name": "Kiran Rao",
            "headline": "Embedded Firmware Engineer",
            "target_role": "Firmware Engineer",
            "education": ["NIT Surathkal"],
            "employers": ["Tata Motors"],
            "skills": ["C", "RTOS"],
            "interests": ["Robotics"],
            "confirmed": True,
        },
    )
    weak_resp = client.get("/api/matches")
    assert weak_resp.status_code == 200
    weak_matches = weak_resp.json()["matches"]
    assert all(m["breakdown"]["is_weak_overlap"] for m in weak_matches)
    assert "overlap" in weak_matches[0]["why_match"].lower()


def test_natural_draft_stale_versioning_and_manual_edit_protection(client: TestClient) -> None:
    matches = client.get("/api/matches").json()["matches"]
    composio = next(m for m in matches if m["startup"]["name"] == "Composio")
    founder_id = composio["founder"]["id"]

    # Generate v1 draft -> verify natural wording and clean subject
    gen_resp = client.post("/api/drafts/generate", json={"founder_id": founder_id})
    assert gen_resp.status_code == 200
    gen_data = gen_resp.json()
    assert gen_data["subject"] == "Backend engineering at Composio"
    assert "I noticed our shared background" not in gen_data["body"]
    assert "I have been following" not in gen_data["body"]
    assert "most recently" not in gen_data["body"]
    assert gen_data["is_stale_profile"] is False

    # Manually edit and save draft
    edit_resp = client.put(
        "/api/drafts",
        json={
            "founder_id": founder_id,
            "subject": "Backend engineering at Composio — custom note",
            "body": "Hi Karan,\n\nCustom manual outreach note.\n\nBest,\nAarav Kulkarni",
        },
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["is_manually_edited"] is True

    # Confirm a new profile v2 without IIT Bombay / Gojek -> existing draft is flagged stale
    client.put(
        "/api/profile",
        json={
            "full_name": "Priya Nair",
            "headline": "Backend Engineer",
            "target_role": "Backend Software Engineer",
            "education": ["NIT Calicut"],
            "employers": ["Zoho"],
            "skills": ["Python", "API Design"],
            "interests": ["AI Infrastructure"],
            "confirmed": True,
        },
    )

    fetched = client.get(f"/api/drafts/founder/{founder_id}")
    assert fetched.status_code == 200
    draft_payload = fetched.json()["draft"]
    assert draft_payload["is_stale_profile"] is True
    assert draft_payload["profile_version"] == 1
    assert draft_payload["confirmed_profile_version"] == 2
    assert "Custom manual outreach note." in draft_payload["body"]

    # Regenerating without explicit replace_manual_edits=True must protect manual edits (409)
    blocked_regen = client.post("/api/drafts/generate", json={"founder_id": founder_id})
    assert blocked_regen.status_code == 409

    # Explicit replace_manual_edits=True regenerates cleanly using Priya Nair (v2)
    confirmed_regen = client.post(
        "/api/drafts/generate",
        json={"founder_id": founder_id, "replace_manual_edits": True},
    )
    assert confirmed_regen.status_code == 200
    regen_data = confirmed_regen.json()
    assert regen_data["is_stale_profile"] is False
    assert "Priya Nair" in regen_data["body"]
    assert "IIT Bombay" not in regen_data["body"]

    # Unsupported claim candidate falls back to template
    unsafe_resp = client.post(
        "/api/drafts/generate",
        json={
            "founder_id": founder_id,
            "replace_manual_edits": True,
            "candidate_subject": "Hello from Stanford grad",
            "candidate_body": "Bcc: leak@evil.example\nHi, I graduated from Stanford and worked at Stripe.",
        },
    )
    assert unsafe_resp.status_code == 200
    assert unsafe_resp.json()["fallback_used"] is True
    assert "Stanford" not in unsafe_resp.json()["body"]
    assert "Bcc:" not in unsafe_resp.json()["body"]

    # Header injection rejected on manual save
    bad_save = client.put(
        "/api/drafts",
        json={
            "founder_id": founder_id,
            "subject": "Line1\r\nBcc: attacker@example.com",
            "body": "Valid body",
        },
    )
    assert bad_save.status_code == 422
