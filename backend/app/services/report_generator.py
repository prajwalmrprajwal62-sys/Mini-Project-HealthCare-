"""Deterministic English and Kannada draft report generator driven solely by verified JSON."""

from __future__ import annotations

from typing import Any

from ..config import REPORT_GENERATOR_VERSION, REPORT_SAFETY_NOTICE_EN
from .kannada_templates import render_kannada_draft

REVIEW_STATUS_EN: dict[str, str] = {
    "pending_review": "Pending cardiologist review",
    "edited_by_reviewer": "Edited by reviewer",
    "approved": "Approved",
    "requires_reprocessing": "Requires reprocessing",
}

EVIDENCE_SOURCE_EN: dict[str, str] = {
    "public_annotation": "public annotation file (model confidence unavailable)",
    "signal_peak_detector": "bounded bandpass peak detector (model confidence unavailable)",
}


def _fmt(value: Any) -> str:
    if value is None:
        return "Not available"
    return str(value)


def _select_report_priority_events(events: list[dict[str, Any]], limit: int = 24) -> list[dict[str, Any]]:
    """List pre-drawn/priority events in the draft report so large records (e.g., 119) stay concise."""
    with_strips = [e for e in events if e.get("strip_path")]
    chosen = with_strips[:limit] if with_strips else events[:limit]
    return sorted(chosen, key=lambda e: (e.get("time_seconds", 0), e.get("type", "")))


def generate_english_report(data: dict[str, Any], review_status: str = "pending_review") -> str:
    """Populate the deterministic English draft strictly from verified JSON fields."""
    rec_id = data.get("recording_id", "Not available")
    dataset = data.get("dataset", "Not available")
    lead = data.get("lead_name", "Not available")
    duration_s = _fmt(data.get("duration_seconds"))
    duration_m = _fmt(data.get("duration_minutes"))
    fs = _fmt(data.get("sampling_frequency_hz"))
    avg_hr = _fmt(data.get("average_heart_rate_bpm"))
    min_hr = _fmt(data.get("minimum_heart_rate_bpm"))
    max_hr = _fmt(data.get("maximum_heart_rate_bpm"))
    beats = _fmt(data.get("number_of_beats"))
    sig_q = data.get("signal_quality")
    sig_q_line = f"{sig_q}% (heuristic estimate)" if sig_q is not None else "Not available"

    longest_rr = data.get("longest_rr_seconds")
    longest_start = data.get("longest_rr_start_seconds")
    if longest_rr is not None and longest_start is not None:
        longest_line = (
            f"Longest detected R–R interval: {longest_rr} seconds, starting at {longest_start} seconds. "
            "Inspect the corresponding ECG strip before interpreting this interval as a pause; "
            "missed detections can produce an apparent gap."
        )
    else:
        longest_line = "Longest detected R–R interval: Not available."

    min_range_min = data.get("minute_hr_min_bpm")
    min_range_max = data.get("minute_hr_max_bpm")
    if min_range_min is not None and min_range_max is not None:
        minute_hr_line = f"One-minute mean heart-rate range: {min_range_min} to {min_range_max} bpm."
    else:
        minute_hr_line = "One-minute mean heart-rate range: Not available."

    non_normal_beats = data.get("non_normal_beat_count", data.get("flagged_event_total", 0))
    unreviewed_beats = data.get("unreviewed_flagged_beat_count", non_normal_beats)
    noise_count = data.get("noise_artifact_count", 0)
    rhythm_markers = data.get("rhythm_marker_count", 0)
    derived_intervals = data.get("derived_interval_count", 0)
    priority_limit = int(data.get("report_priority_count") or 24)
    events = _select_report_priority_events(data.get("events", []), limit=priority_limit)
    ev_source = EVIDENCE_SOURCE_EN.get(
        str(data.get("evidence_source", "")), "Not available"
    )
    status_label = REVIEW_STATUS_EN.get(review_status, review_status)
    version = data.get("event_source_version", "Not available")
    generated_at = data.get("generated_at", "Not available")

    event_lines: list[str] = []
    if not events:
        event_lines.append("No flagged events were extracted for strip review.")
    else:
        for ev in events:
            sym = ev.get("annotation_symbol")
            sym_note = f" [symbol: {sym}]" if sym and sym != "RR_MAX" else ""
            event_lines.append(
                f"- {ev.get('label', 'Annotated event')}{sym_note} at {ev.get('time_seconds')} seconds "
                f"(status: {ev.get('review_status', 'pending')})"
            )

    events_block = "\n".join(event_lines)

    return f"""DRAFT ECG REPORT

RECORDING INFORMATION
Recording ID: {rec_id}
Dataset: {dataset}
Analysed lead: {lead}
Recording duration: {duration_s} seconds ({duration_m} minutes)
Sampling frequency: {fs} Hz
Analysis timestamp: {generated_at}
Evidence source: {ev_source} ({version})
Review status: {status_label}

HEART-RATE SUMMARY
Average heart rate: {avg_hr} bpm
Minimum beat-to-beat heart rate (single interval): {min_hr} bpm
Maximum beat-to-beat heart rate (single interval): {max_hr} bpm
Note: Minimum and maximum values reflect individual beat-to-beat intervals and cannot show whether bradycardia or tachycardia is sustained.
{minute_hr_line}
Total beats analysed: {beats}
Signal quality: {sig_q_line}
{longest_line}

FLAGGED OR ANNOTATED EVENTS
Non-normal or unclassifiable beats: {non_normal_beats}
Unreviewed flagged beats: {unreviewed_beats}
Signal-quality/artifact markers: {noise_count}
Rhythm change markers (informational, not counted as abnormal beats): {rhythm_markers}
Derived summary intervals (longest R–R): {derived_intervals}
Priority entries listed for strip inspection: {len(events)}
{events_block}

CLINICAL REVIEW AND SAFETY STATEMENT
{REPORT_SAFETY_NOTICE_EN}
"""


def generate_bilingual_deterministic_report(
    data: dict[str, Any],
    review_status: str = "pending_review",
) -> dict[str, str]:
    """Generate paired English and Kannada drafts strictly from the verified JSON."""
    return {
        "english_text": generate_english_report(data, review_status=review_status),
        "kannada_text": render_kannada_draft(data, review_status=review_status),
        "generator_mode": "deterministic",
        "report_version": REPORT_GENERATOR_VERSION,
    }
