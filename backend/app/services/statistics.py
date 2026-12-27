"""Heart-rate statistics and canonical verified JSON payload builder."""

from __future__ import annotations

import hashlib
import json
from typing import Any

import numpy as np

from ..db import utc_now_iso


def compute_source_hash(payload: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hash over core numerical facts."""
    core = {
        "recording_id": payload.get("recording_id"),
        "dataset": payload.get("dataset"),
        "duration_seconds": payload.get("duration_seconds"),
        "sampling_frequency_hz": payload.get("sampling_frequency_hz"),
        "channel_count": payload.get("channel_count"),
        "average_heart_rate_bpm": payload.get("average_heart_rate_bpm"),
        "minimum_heart_rate_bpm": payload.get("minimum_heart_rate_bpm"),
        "maximum_heart_rate_bpm": payload.get("maximum_heart_rate_bpm"),
        "minute_hr_min_bpm": payload.get("minute_hr_min_bpm"),
        "minute_hr_max_bpm": payload.get("minute_hr_max_bpm"),
        "number_of_beats": payload.get("number_of_beats"),
        "normal_beat_count": payload.get("normal_beat_count"),
        "non_normal_beat_count": payload.get("non_normal_beat_count"),
        "noise_artifact_count": payload.get("noise_artifact_count"),
        "rhythm_marker_count": payload.get("rhythm_marker_count"),
        "derived_interval_count": payload.get("derived_interval_count"),
        "report_priority_count": payload.get("report_priority_count"),
        "flagged_event_total": payload.get("flagged_event_total"),
        "longest_rr_seconds": payload.get("longest_rr_seconds"),
        "longest_rr_start_seconds": payload.get("longest_rr_start_seconds"),
        "signal_quality": payload.get("signal_quality"),
        "event_source_version": payload.get("event_source_version"),
        "annotated_symbol_counts": payload.get("annotated_symbol_counts"),
    }
    encoded = json.dumps(core, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def calculate_statistics(
    record: dict[str, Any],
    extraction: dict[str, Any],
    quality_info: dict[str, Any],
) -> dict[str, Any]:
    """Build the verified structured JSON object used as the sole numeric source for reports."""
    signal = np.asarray(record["signal"], dtype=np.float64)
    fs = float(record["sampling_frequency_hz"])
    beat_samples = np.asarray(extraction["beat_samples"], dtype=np.int64)
    duration_seconds = round(float(len(signal) / fs), 2)

    avg_hr: float | None = None
    min_hr: float | None = None
    max_hr: float | None = None
    rr_count = 0
    minute_hr_series: list[dict[str, float]] = []
    minute_hr_min: float | None = None
    minute_hr_max: float | None = None

    if len(beat_samples) >= 2:
        rr_seconds = np.diff(beat_samples) / fs
        beat_end_times = beat_samples[1:] / fs
        valid_mask = (rr_seconds > 0.25) & (rr_seconds < 2.5)
        valid_rr = rr_seconds[valid_mask]
        valid_times = beat_end_times[valid_mask]
        rr_count = int(len(valid_rr))

        if rr_count > 0:
            mean_rr = float(np.mean(valid_rr))
            avg_hr = round(60.0 / mean_rr, 1)
            inst_hr = 60.0 / valid_rr
            min_hr = round(float(np.min(inst_hr)), 1)
            max_hr = round(float(np.max(inst_hr)), 1)

            total_full_minutes = int(duration_seconds // 60)
            for minute in range(total_full_minutes):
                t0 = minute * 60.0
                t1 = (minute + 1) * 60.0
                in_min = (valid_times >= t0) & (valid_times < t1)
                if np.any(in_min):
                    m_mean_rr = float(np.mean(valid_rr[in_min]))
                    minute_hr_series.append(
                        {"minute": minute + 1, "bpm": round(60.0 / m_mean_rr, 1)}
                    )
            if minute_hr_series:
                bpms = [pt["bpm"] for pt in minute_hr_series]
                minute_hr_min = round(float(min(bpms)), 1)
                minute_hr_max = round(float(max(bpms)), 1)

    events_public = [
        {
            "id": ev["id"],
            "type": ev["type"],
            "label": ev["label"],
            "annotation_symbol": ev["annotation_symbol"],
            "sample": ev["sample"],
            "time_seconds": ev["time_seconds"],
            "end_time_seconds": ev["end_time_seconds"],
            "confidence": None,
            "evidence_source": ev["evidence_source"],
            "signal_quality": ev["signal_quality"],
            "strip_path": ev["strip_path"],
            "review_status": ev["review_status"],
            "reviewer_comment": ev["reviewer_comment"],
        }
        for ev in extraction["events"]
    ]

    summary: dict[str, Any] = {
        "recording_id": record["recording_id"],
        "record_name": record["record_name"],
        "dataset": record["dataset"],
        "lead_name": record["lead_name"],
        "channels": record["channels"],
        "units": record.get("units", "mV"),
        "duration_seconds": duration_seconds,
        "duration_minutes": round(duration_seconds / 60.0, 2),
        "sampling_frequency_hz": round(fs, 2),
        "channel_count": int(record["channel_count"]),
        "average_heart_rate_bpm": avg_hr,
        "minimum_heart_rate_bpm": min_hr,
        "maximum_heart_rate_bpm": max_hr,
        "minute_hr_min_bpm": minute_hr_min,
        "minute_hr_max_bpm": minute_hr_max,
        "minute_hr_series": minute_hr_series,
        "number_of_beats": int(len(beat_samples)),
        "normal_beat_count": int(extraction["normal_beat_count"]),
        "rr_interval_count": rr_count,
        "longest_rr_seconds": extraction["longest_rr_seconds"],
        "longest_rr_start_seconds": extraction["longest_rr_start_seconds"],
        "signal_quality": quality_info.get("usable_percent"),
        "signal_quality_method": quality_info.get("method"),
        "annotated_symbol_counts": extraction["annotated_symbol_counts"],
        "flagged_event_total": int(extraction["flagged_event_total"]),
        "non_normal_beat_count": int(extraction.get("non_normal_beat_count", extraction["flagged_event_total"])),
        "noise_artifact_count": int(extraction.get("noise_artifact_count", 0)),
        "rhythm_marker_count": int(extraction.get("rhythm_marker_count", 0)),
        "derived_interval_count": int(extraction.get("derived_interval_count", 0)),
        "unreviewed_flagged_beat_count": int(extraction.get("non_normal_beat_count", 0)),
        "events_extracted_count": len(events_public),
        "report_priority_count": min(
            24,
            sum(1 for e in events_public if e.get("strip_path")) or len(events_public),
        ),
        "evidence_source": extraction["evidence_source"],
        "event_source_version": extraction["event_source_version"],
        "events": events_public,
        "report_status": "pending_review",
        "reviewer_comment": "",
        "generated_at": utc_now_iso(),
    }
    summary["source_json_hash"] = compute_source_hash(summary)
    return summary
