"""Automated tests covering data loading, statistics, validation, LLM fallback, and API flow."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.main import app  # noqa: E402
from app.services.data_loader import ECGLoadError, load_csv_record, load_sample_record  # noqa: E402
from app.services.event_extractor import extract_events_and_strips  # noqa: E402
from app.services.llm_report_service import generate_report_with_optional_llm  # noqa: E402
from app.services.preprocessing import estimate_signal_quality  # noqa: E402
from app.services.report_generator import generate_bilingual_deterministic_report  # noqa: E402
from app.services.report_validator import validate_bilingual_report  # noqa: E402
from app.services.statistics import calculate_statistics  # noqa: E402


def test_load_mitdb_100_and_invalid() -> None:
    rec = load_sample_record("mitdb_100")
    assert rec["recording_id"] == "mitdb_100"
    assert rec["sampling_frequency_hz"] == 360.0
    assert rec["channel_count"] == 2
    assert len(rec["signal"]) > 600_000
    assert rec["has_annotations"] is True

    with pytest.raises(ECGLoadError):
        load_sample_record("mitdb_does_not_exist")


def test_statistics_events_and_no_invented_confidence() -> None:
    rec = load_sample_record("mitdb_100")
    quality = estimate_signal_quality(rec["signal"], rec["sampling_frequency_hz"])
    extraction = extract_events_and_strips(rec, quality, max_flagged_events=24)
    summary = calculate_statistics(rec, extraction, quality)

    assert summary["duration_seconds"] > 1790
    assert 50 < summary["average_heart_rate_bpm"] < 110
    assert summary["minimum_heart_rate_bpm"] <= summary["average_heart_rate_bpm"] <= summary["maximum_heart_rate_bpm"]
    assert summary["number_of_beats"] > 2000
    assert summary["non_normal_beat_count"] == 34  # 33 'A' + 1 'V' on MIT-BIH 100
    assert summary["noise_artifact_count"] == 0
    assert summary["rhythm_marker_count"] == 1
    assert summary["derived_interval_count"] == 1
    assert summary["longest_rr_seconds"] is not None
    assert len(summary["events"]) == 36  # ALL events stored (34 beats + 1 rhythm marker + 1 RR_MAX)
    assert sum(1 for e in summary["events"] if e["strip_path"]) == 24
    for ev in summary["events"]:
        assert ev["confidence"] is None
        assert ev["evidence_source"] == "public_annotation"


def test_mitdb_119_separates_rhythm_markers_from_pvcs() -> None:
    rec = load_sample_record("mitdb_119")
    quality = estimate_signal_quality(rec["signal"], rec["sampling_frequency_hz"])
    extraction = extract_events_and_strips(rec, quality, max_flagged_events=24)
    summary = calculate_statistics(rec, extraction, quality)
    assert summary["non_normal_beat_count"] == 444
    assert summary["noise_artifact_count"] == 4
    assert summary["rhythm_marker_count"] == 103
    assert len(summary["events"]) == 552
    assert sum(1 for e in summary["events"] if e["strip_path"]) == 24


def test_validator_passes_deterministic_and_catches_hallucinations() -> None:
    rec = load_sample_record("mitdb_100")
    quality = estimate_signal_quality(rec["signal"], rec["sampling_frequency_hz"])
    extraction = extract_events_and_strips(rec, quality, max_flagged_events=8)
    summary = calculate_statistics(rec, extraction, quality)

    draft = generate_bilingual_deterministic_report(summary)
    passed = validate_bilingual_report(summary, draft["english_text"], draft["kannada_text"])
    assert passed["passed"] is True, passed["issues"]
    assert passed["numeric_consistency_percent"] == 100.0

    # Inject hallucinated heart rate in English
    tampered_en = draft["english_text"].replace(
        f"Average heart rate: {summary['average_heart_rate_bpm']} bpm",
        "Average heart rate: 199.7 bpm",
    )
    failed_num = validate_bilingual_report(summary, tampered_en, draft["kannada_text"])
    assert failed_num["passed"] is False
    assert 199.7 in failed_num["english"]["mismatched_numbers"]

    # Inject altered number in Kannada
    tampered_kn = draft["kannada_text"].replace(
        f"ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ {summary['average_heart_rate_bpm']}",
        "ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ 212.4",
    )
    failed_kn = validate_bilingual_report(summary, draft["english_text"], tampered_kn)
    assert failed_kn["passed"] is False
    assert 212.4 in failed_kn["kannada"]["mismatched_numbers"]

    # Swap min and max HR (both numbers exist in JSON whitelist — field binding MUST catch!)
    min_hr = summary["minimum_heart_rate_bpm"]
    max_hr = summary["maximum_heart_rate_bpm"]
    swapped_en = (
        draft["english_text"]
        .replace(f"Minimum beat-to-beat heart rate (single interval): {min_hr} bpm", f"Minimum beat-to-beat heart rate (single interval): {max_hr} bpm")
        .replace(f"Maximum beat-to-beat heart rate (single interval): {max_hr} bpm", f"Maximum beat-to-beat heart rate (single interval): {min_hr} bpm")
    )
    failed_swap_en = validate_bilingual_report(summary, swapped_en, draft["kannada_text"])
    assert failed_swap_en["passed"] is False
    assert len(failed_swap_en["english"]["field_mismatches"]) == 2

    swapped_kn = (
        draft["kannada_text"]
        .replace(f"ಕನಿಷ್ಠ ಬಡಿತ-ಬಡಿತ ಹೃದಯ ಬಡಿತ (ಒಂದು ಅಂತರ): ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ {min_hr}", f"ಕನಿಷ್ಠ ಬಡಿತ-ಬಡಿತ ಹೃದಯ ಬಡಿತ (ಒಂದು ಅಂತರ): ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ {max_hr}")
        .replace(f"ಗರಿಷ್ಠ ಬಡಿತ-ಬಡಿತ ಹೃದಯ ಬಡಿತ (ಒಂದು ಅಂತರ): ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ {max_hr}", f"ಗರಿಷ್ಠ ಬಡಿತ-ಬಡಿತ ಹೃದಯ ಬಡಿತ (ಒಂದು ಅಂತರ): ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ {min_hr}")
    )
    failed_swap_kn = validate_bilingual_report(summary, draft["english_text"], swapped_kn)
    assert failed_swap_kn["passed"] is False
    assert len(failed_swap_kn["kannada"]["field_mismatches"]) == 2

    # Remove safety notice
    no_safety = draft["english_text"].replace("It is not a final diagnosis.", "")
    failed_safety = validate_bilingual_report(summary, no_safety, draft["kannada_text"])
    assert failed_safety["passed"] is False
    assert failed_safety["english"]["safety_statement_present"] is False

    # Forbidden diagnostic phrase
    diag_text = draft["english_text"] + "\nThis is a confirmed diagnosis of arrhythmia.\n"
    failed_diag = validate_bilingual_report(summary, diag_text, draft["kannada_text"])
    assert failed_diag["passed"] is False
    assert "confirmed diagnosis" in failed_diag["english"]["forbidden_phrases_found"]


def test_llm_fallback_when_disabled() -> None:
    rec = load_sample_record("mitdb_100")
    quality = estimate_signal_quality(rec["signal"], rec["sampling_frequency_hz"])
    extraction = extract_events_and_strips(rec, quality, max_flagged_events=5)
    summary = calculate_statistics(rec, extraction, quality)

    res = generate_report_with_optional_llm(summary, use_llm=True)
    assert res["generator_mode"] == "deterministic"
    assert res["validation"]["passed"] is True
    assert "fallback" in res["llm_status"]


def test_csv_loader_rejects_bad_csv(tmp_path: Path) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("col1,col2\nabc,def\nghi,jkl\n" * 5, encoding="utf-8")
    with pytest.raises(ECGLoadError):
        load_csv_record(bad, "csv_bad", sampling_frequency_hz=250.0)

    # Valid synthetic sine-wave CSV
    t = np.arange(0, 6.0, 1.0 / 250.0)
    sig = 0.8 * np.sin(2 * np.pi * 1.2 * t)
    good = tmp_path / "good.csv"
    buf = io.StringIO()
    buf.write("time,ecg\n")
    for ti, si in zip(t, sig):
        buf.write(f"{ti:.4f},{si:.4f}\n")
    good.write_text(buf.getvalue(), encoding="utf-8")
    loaded = load_csv_record(good, "csv_good", sampling_frequency_hz=250.0)
    assert loaded["sampling_frequency_hz"] == 250.0
    assert len(loaded["signal"]) == len(t)


def test_api_end_to_end() -> None:
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        recs = client.get("/api/recordings")
        assert recs.status_code == 200
        ids = [r["recording_id"] for r in recs.json()["recordings"]]
        assert "mitdb_100" in ids

        proc = client.post("/api/recordings/mitdb_100/process")
        assert proc.status_code == 200
        summary = proc.json()["summary"]
        assert summary["number_of_beats"] > 2000

        wf = client.get("/api/recordings/mitdb_100/waveform?start_s=0&end_s=15")
        assert wf.status_code == 200
        assert len(wf.json()["points"]) > 100

        events_payload = client.get("/api/recordings/mitdb_100/events?offset=0&limit=25").json()
        assert events_payload["total"] == 36
        assert len(events_payload["events"]) == 25
        all_events = client.get("/api/recordings/mitdb_100/events").json()["events"]
        assert len(all_events) == 36
        unrendered = [e for e in all_events if not e["strip_path"]]
        assert len(unrendered) == 12
        rendered_detail = client.get(f"/api/events/{unrendered[0]['id']}")
        assert rendered_detail.status_code == 200
        assert rendered_detail.json()["strip_path"] is not None
        first_id = all_events[0]["id"]

        rev = client.post(
            f"/api/events/{first_id}/review",
            json={"review_status": "confirmed_for_review", "reviewer_comment": "Checked strip."},
        )
        assert rev.status_code == 200
        assert rev.json()["event"]["review_status"] == "confirmed_for_review"

        rep_res = client.get("/api/reports/mitdb_100")
        assert rep_res.status_code == 200
        rep = rep_res.json()["report"]
        assert rep["validation"]["passed"] is True
        assert "Unreviewed flagged beats: 34" in rep["english_text"]
        assert "ಪರಿಶೀಲಿಸದ ಗುರುತಿಸಿದ ಬಡಿತಗಳು: 34" in rep["kannada_text"]

        # Reject invalid edit approval
        bad_save = client.post(
            "/api/reports/mitdb_100/save",
            json={
                "english_text": rep["english_text"] + "\nExtra value 9876 bpm.\n",
                "kannada_text": rep["kannada_text"],
                "reviewer_comment": "Testing validator",
            },
        )
        assert bad_save.status_code == 200
        assert bad_save.json()["validation"]["passed"] is False

        blocked_approve = client.post(
            "/api/reports/mitdb_100/approve",
            json={"reviewer_comment": "Should fail"},
        )
        assert blocked_approve.status_code == 409

        # Restore valid deterministic draft & approve
        regen = client.post("/api/reports/mitdb_100/generate", json={"use_llm": False})
        assert regen.status_code == 200
        approved = client.post(
            "/api/reports/mitdb_100/approve",
            json={"reviewer_comment": "Draft verified for demo."},
        )
        assert approved.status_code == 200
        assert approved.json()["report"]["report_status"] == "approved"

        # Reset back to pending_review so initial demo opens fresh
        client.post(
            "/api/reports/mitdb_100/request-review",
            json={"reviewer_comment": ""},
        )
        html_res = client.get("/api/reports/mitdb_100/html")
        assert html_res.status_code == 200
        assert "ಕರಡು ECG ವರದಿ" in html_res.text

        # Invalid upload type returns clear 400
        bad_up = client.post(
            "/api/recordings/upload",
            files=[("files", ("notes.txt", b"not an ecg", "text/plain"))],
        )
        assert bad_up.status_code == 400


def test_event_review_resets_approved_report() -> None:
    with TestClient(app) as client:
        client.post("/api/recordings/mitdb_100/process")
        events = client.get("/api/recordings/mitdb_100/events").json()["events"]
        assert len(events) > 0
        ev_id = events[0]["id"]

        approved = client.post(
            "/api/reports/mitdb_100/approve",
            json={"reviewer_comment": "Initial sign-off."},
        )
        assert approved.status_code == 200
        assert approved.json()["report"]["report_status"] == "approved"

        rev = client.post(
            f"/api/events/{ev_id}/review",
            json={"review_status": "needs_further_review", "reviewer_comment": "Re-examining."},
        )
        assert rev.status_code == 200
        assert rev.json()["report_reset_to_pending"] is True

        rep_after = client.get("/api/reports/mitdb_100").json()["report"]
        assert rep_after["report_status"] == "pending_review"


def test_upload_blocked_when_allow_upload_false(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.config as cfg

    monkeypatch.setattr(cfg, "ALLOW_UPLOAD", False)
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["allow_upload"] is False

        resp = client.post(
            "/api/recordings/upload",
            files=[("files", ("sample.csv", b"time,ecg\n0,0.1\n", "text/csv"))],
        )
        assert resp.status_code == 403
        assert "local version only" in resp.json()["detail"].lower()


def test_symbol_map_beat_codes_and_escape_beat() -> None:
    from app.services.event_extractor import SYMBOL_MAP

    for code in ("r", "e", "j", "n", "?", "E"):
        assert code in SYMBOL_MAP
    assert SYMBOL_MAP["E"][0] == "ventricular_escape_beat"
    assert SYMBOL_MAP["E"][0] != "possible_premature_ventricular_beat"


def test_strip_filter_label() -> None:
    from app.services.preprocessing import effective_bandpass_label

    assert "0.5–40 Hz" in effective_bandpass_label(360.0, 650000)
    assert "0.5–29 Hz" in effective_bandpass_label(60.0, 6000)


def test_review_approve_and_reprocess_flow() -> None:
    url = "/api/reports/mitdb_100"
    with TestClient(app) as client:
        client.post("/api/recordings/mitdb_100/process")
        client.post(f"{url}/generate", json={})
        listed = client.get("/api/recordings/mitdb_100/events", params={"limit": 1000}).json()["events"]
        beat = next(e for e in listed if e["annotation_symbol"] == "A")
        review = f"/api/events/{beat['id']}/review"
        client.post(review, json={"review_status": "confirmed_for_review", "reviewer_comment": "checked"})
        assert client.post(f"{url}/approve", json={}).status_code == 200

        client.post("/api/recordings/mitdb_100/process")
        again = client.get("/api/recordings/mitdb_100/events", params={"limit": 1000}).json()["events"]
        kept = next(e for e in again if e["sample"] == beat["sample"])
        assert (kept["review_status"], kept["reviewer_comment"]) == ("confirmed_for_review", "checked")
        assert client.post(f"{url}/approve", json={}).status_code == 200

        client.post(f"{url}/request-review?reprocess=true", json={})
        assert client.post(f"{url}/approve", json={}).status_code == 409
        client.post("/api/recordings/mitdb_100/process")
        assert client.post(review, json={"review_status": "pending", "reviewer_comment": ""}).status_code == 200
