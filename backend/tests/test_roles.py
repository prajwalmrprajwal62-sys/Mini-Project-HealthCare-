"""Tests for Technician / Cardiologist demo roles, hand-over state, and audit actors."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.main import app  # noqa: E402

TECH = {"X-Demo-Role": "technician"}
CARDIO = {"X-Demo-Role": "cardiologist"}


def _prepare_pending_mitdb_100(client: TestClient) -> dict:
    # Ensure a clean pending draft before each role test (even if prior test approved it).
    client.post("/api/recordings/mitdb_100/process", headers=CARDIO)
    gen = client.post("/api/reports/mitdb_100/generate", json={"use_llm": False}, headers=CARDIO)
    assert gen.status_code == 200
    return gen.json()["report"]


def test_invalid_role_header_returns_400() -> None:
    with TestClient(app) as client:
        resp = client.post("/api/recordings/mitdb_100/process", headers={"X-Demo-Role": "admin"})
        assert resp.status_code == 400


def test_technician_cannot_edit_approve_or_send_back() -> None:
    with TestClient(app) as client:
        rep = _prepare_pending_mitdb_100(client)

        approve = client.post(
            "/api/reports/mitdb_100/approve",
            json={"reviewer_comment": "Tech attempt"},
            headers=TECH,
        )
        assert approve.status_code == 403

        save = client.post(
            "/api/reports/mitdb_100/save",
            json={
                "english_text": rep["english_text"],
                "kannada_text": rep["kannada_text"],
                "reviewer_comment": "Tech edit",
            },
            headers=TECH,
        )
        assert save.status_code == 403

        send_back = client.post(
            "/api/reports/mitdb_100/request-review?reprocess=false",
            json={"reviewer_comment": "Tech send back"},
            headers=TECH,
        )
        assert send_back.status_code == 403

        reproc_flag = client.post(
            "/api/reports/mitdb_100/request-review?reprocess=true",
            json={"reviewer_comment": "Tech mark reprocess"},
            headers=TECH,
        )
        assert reproc_flag.status_code == 403


def test_handover_send_approve_lock_and_send_back() -> None:
    with TestClient(app) as client:
        _prepare_pending_mitdb_100(client)

        # Cardiologist cannot invoke technician-only send endpoint.
        bad_send = client.post(
            "/api/reports/mitdb_100/send",
            json={"reviewer_comment": "Wrong role"},
            headers=CARDIO,
        )
        assert bad_send.status_code == 403

        # Technician sends report -> sets sent_at and shows up in /api/recordings.
        sent = client.post(
            "/api/reports/mitdb_100/send",
            json={"reviewer_comment": "Ready for cardiologist review."},
            headers=TECH,
        )
        assert sent.status_code == 200
        sent_report = sent.json()["report"]
        assert sent_report["sent_at"] is not None
        assert sent_report["reviewer_comment"] == "Ready for cardiologist review."

        recs = client.get("/api/recordings").json()["recordings"]
        rec100 = next(r for r in recs if r["recording_id"] == "mitdb_100")
        assert rec100["sent_at"] == sent_report["sent_at"]

        # Regenerating draft clears sent_at.
        regen = client.post("/api/reports/mitdb_100/generate", json={"use_llm": False}, headers=TECH)
        assert regen.status_code == 200
        assert regen.json()["report"]["sent_at"] is None

        # Send again, then cardiologist approves.
        assert (
            client.post(
                "/api/reports/mitdb_100/send",
                json={"reviewer_comment": "Second handover."},
                headers=TECH,
            ).status_code
            == 200
        )
        approved = client.post(
            "/api/reports/mitdb_100/approve",
            json={"reviewer_comment": "Approved by cardiologist."},
            headers=CARDIO,
        )
        assert approved.status_code == 200
        assert approved.json()["report"]["report_status"] == "approved"

        # Once approved, technician is locked out of regenerating, reprocessing, reviewing events, and sending.
        assert client.post("/api/reports/mitdb_100/generate", json={"use_llm": False}, headers=TECH).status_code == 403
        assert client.post("/api/recordings/mitdb_100/process", headers=TECH).status_code == 403
        assert client.post("/api/reports/mitdb_100/send", json={"reviewer_comment": "Retry"}, headers=TECH).status_code == 403
        events = client.get("/api/recordings/mitdb_100/events").json()["events"]
        assert (
            client.post(
                f"/api/events/{events[0]['id']}/review",
                json={"review_status": "marked_noise", "reviewer_comment": "Blocked"},
                headers=TECH,
            ).status_code
            == 403
        )

        # Cardiologist sends back -> clears sent_at and keeps reviewer comment.
        returned = client.post(
            "/api/reports/mitdb_100/request-review?reprocess=false",
            json={"reviewer_comment": "Please check strip at 00:00."},
            headers=CARDIO,
        )
        assert returned.status_code == 200
        ret_report = returned.json()["report"]
        assert ret_report["report_status"] == "pending_review"
        assert ret_report["sent_at"] is None
        assert ret_report["reviewer_comment"] == "Please check strip at 00:00."

        # Verify audit trail recorded both roles properly.
        audit = client.get("/api/reports/mitdb_100").json()["audit_trail"]
        actions_actors = {(entry["action"], entry["actor"]) for entry in audit}
        assert ("report_sent_to_cardiologist", "Technician") in actions_actors
        assert ("report_approved", "Cardiologist") in actions_actors
        assert ("report_sent_back_to_technician", "Cardiologist") in actions_actors
        # Clean up reviewer comment/state so local demo starts fresh.
        client.post("/api/recordings/mitdb_100/process", headers=CARDIO)
