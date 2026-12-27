"""Tests for draft_checker and safe placeholder-only LLM wording integration."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import app.config as cfg  # noqa: E402
from app.services.draft_checker import check_draft, fill  # noqa: E402
from app.services.llm_report_service import generate_report_with_optional_llm  # noqa: E402


def _sample_data() -> dict:
    return {
        "recording_id": "mitdb_100",
        "dataset": "MIT-BIH Arrhythmia Database",
        "lead_name": "MLII",
        "duration_seconds": 1805.56,
        "duration_minutes": 30.09,
        "sampling_frequency_hz": 360.0,
        "average_heart_rate_bpm": 75.5,
        "minimum_heart_rate_bpm": 53.1,
        "maximum_heart_rate_bpm": 114.9,
        "number_of_beats": 2273,
        "non_normal_beat_count": 34,
        "noise_artifact_count": 0,
        "rhythm_marker_count": 1,
        "derived_interval_count": 1,
        "unreviewed_flagged_beat_count": 34,
        "longest_rr_seconds": 1.131,
        "longest_rr_start_seconds": 1518.87,
        "signal_quality": 100.0,
        "annotated_symbol_counts": {"N": 2239, "A": 33, "V": 1, "+": 1},
        "evidence_source": "public_annotation",
        "event_source_version": "annotation_baseline_v1",
        "events": [],
        "generated_at": "2026-12-28T00:00:00+00:00",
    }


def test_valid_placeholder_draft_passes_and_fills() -> None:
    draft = (
        "The average heart rate was {avg_hr} beats per minute. "
        "The longest detected interval was {longest_rr_s} seconds."
    )
    assert check_draft(draft) == []
    filled = fill(draft, {"avg_hr": 75.5, "longest_rr_s": 1.131})
    assert "75.5 beats per minute" in filled
    assert "1.131 seconds" in filled


@pytest.mark.parametrize(
    "bad_draft",
    [
        # Swapped min and max
        "The average heart rate was {avg_hr} beats per minute. The lowest heart rate was {max_hr} beats per minute.",
        "The average heart rate was {avg_hr} beats per minute. The highest heart rate was {min_hr} beats per minute.",
        # Wrong unit
        "The average heart rate was {avg_hr} seconds.",
        "The average heart rate was {avg_hr} bpm. The longest interval was {longest_rr_s} minutes.",
        # Banned clinical phrasing
        "The average heart rate was {avg_hr} bpm. Atrial fibrillation was detected.",
        "The average heart rate was {avg_hr} bpm and the rhythm is regular and healthy.",
        # Count written in words
        "The average heart rate was {avg_hr} bpm. There were five possible ventricular beats.",
        # Kannada / non-ASCII output from LLM
        "The average heart rate was {avg_hr} bpm. ಸರಾಸರಿ ಹೃದಯ ಬಡಿತ ಸರಿಯಾಗಿದೆ.",
        # Wrapped as JSON string
        json.dumps({"english_text": "The average heart rate was {avg_hr} beats per minute."}),
        json.dumps({"summary": "The average heart rate was {avg_hr} bpm. Atrial fibrillation was detected."}),
        json.dumps({"kannada_text": "ಸರಾಸರಿ ಹೃದಯ ಬಡಿತ ಸರಿಯಾಗಿದೆ."}),
        # Literal digit
        "The average heart rate was {avg_hr} bpm across 2273 beats.",
        # Count stated as fact without possible/flagged/annotated
        "The average heart rate was {avg_hr} bpm. There were {v_count} ventricular beats.",
    ],
)
def test_draft_checker_rejects_unsafe_plain_and_json_drafts(bad_draft: str) -> None:
    problems = check_draft(bad_draft)
    assert len(problems) > 0, f"Expected draft to be rejected: {bad_draft!r}"
    with pytest.raises(ValueError, match="draft rejected"):
        fill(bad_draft, {"avg_hr": 75.5, "min_hr": 53.1, "max_hr": 114.9, "longest_rr_s": 1.131, "v_count": 1})


def test_llm_service_accepts_safe_summary_and_rejects_bad_plain_and_json(monkeypatch: pytest.MonkeyPatch) -> None:
    data = _sample_data()
    monkeypatch.setattr(cfg, "LLM_ENABLED", True)

    # Valid placeholder response -> ai_summary populated, Kannada still deterministic template
    monkeypatch.setattr(
        "app.services.llm_report_service._call_llm_provider",
        lambda: (
            "The average heart rate was {avg_hr} beats per minute. Possible ventricular beats were {v_count}.",
            "ollama:mock",
        ),
    )
    ok = generate_report_with_optional_llm(data, use_llm=True)
    assert ok["ai_summary"] == "The average heart rate was 75.5 beats per minute. Possible ventricular beats were 1."
    assert ok["generator_mode"] == "llm_summary_verified"
    assert "ಕರಡು ECG ವರದಿ" in ok["kannada_text"]

    # Unsafe JSON response -> rejected cleanly, ai_summary is None, normal report returned
    bad_json = json.dumps({
        "english_text": "The average heart rate was {avg_hr} bpm. Atrial fibrillation was detected.",
        "kannada_text": "ಹೃದಯ ಬಡಿತ ಸರಿಯಾಗಿದೆ.",
    })
    monkeypatch.setattr(
        "app.services.llm_report_service._call_llm_provider",
        lambda: (bad_json, "ollama:mock"),
    )
    rejected = generate_report_with_optional_llm(data, use_llm=True)
    assert rejected["ai_summary"] is None
    assert rejected["generator_mode"] == "deterministic"
    assert "rejected_fallback_deterministic" in rejected["llm_status"]
    assert "DRAFT ECG REPORT" in rejected["english_text"]
    assert "ಕರಡು ECG ವರದಿ" in rejected["kannada_text"]


def test_words_outside_the_list_and_missing_values_are_rejected():
    from app.services.draft_checker import check_draft, fill

    base = "The average heart rate was {avg_hr} bpm. "
    for extra in ("Everything looks fine.", "The patient is doing well.",
                  "The heart is seriously unwell.", "There were premature beats."):
        assert check_draft(base + extra), extra
    assert check_draft("The average heart rate was {avg_hr} bpm, which is reassuring.")
    try:
        fill(base, {"avg_hr": None})
    except ValueError:
        pass
    else:
        raise AssertionError("a missing value must not be printed")
