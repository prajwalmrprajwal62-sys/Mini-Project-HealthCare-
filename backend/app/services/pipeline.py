"""Orchestration service connecting ECG loading, extraction, statistics, SQLite, and reports."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from ..config import (
    EVENT_SOURCE_VERSION_ANNOTATION,
    JSON_OUTPUT_DIR,
    SAMPLE_CATALOG,
    SAMPLE_DATA_DIR,
)
from ..db import connect, log_audit, utc_now_iso
from .data_loader import load_recording_from_row
from .event_extractor import extract_events_and_strips, render_event_strip_image
from .llm_report_service import generate_report_with_optional_llm
from .preprocessing import estimate_signal_quality, slice_waveform_envelope
from .report_validator import EN_FIELD_PATTERNS, KN_FIELD_PATTERNS, validate_bilingual_report
from .statistics import calculate_statistics

# Lightweight bounded in-memory waveform cache so RAM stays low on small containers (e.g. Render 512 MB).
_SIGNAL_CACHE: dict[str, dict[str, Any]] = {}
_MAX_CACHE_ITEMS = 2


def _cache_signal(recording_id: str, payload: dict[str, Any]) -> None:
    if recording_id in _SIGNAL_CACHE:
        _SIGNAL_CACHE.pop(recording_id)
    elif len(_SIGNAL_CACHE) >= _MAX_CACHE_ITEMS:
        oldest = next(iter(_SIGNAL_CACHE))
        _SIGNAL_CACHE.pop(oldest, None)
    _SIGNAL_CACHE[recording_id] = payload


def seed_sample_catalog() -> None:
    """Register bundled public MIT-BIH sample records in SQLite without overwriting processed rows."""
    now = utc_now_iso()
    with connect() as conn:
        for item in SAMPLE_CATALOG:
            base = SAMPLE_DATA_DIR / item["record_name"]
            exists = conn.execute(
                "SELECT recording_id FROM recordings WHERE recording_id = ?",
                (item["recording_id"],),
            ).fetchone()
            if exists is not None:
                continue
            has_files = base.with_suffix(".hea").exists() and base.with_suffix(".dat").exists()
            has_atr = base.with_suffix(".atr").exists()
            conn.execute(
                """
                INSERT INTO recordings (
                    recording_id, dataset, record_name, source_type, file_path,
                    has_annotations, evidence_source, event_source_version,
                    processing_status, error_message, created_at, updated_at
                )
                VALUES (?, ?, ?, 'sample', ?, ?, 'public_annotation', ?, ?, ?, ?, ?)
                """,
                (
                    item["recording_id"],
                    item["dataset"],
                    item["record_name"],
                    str(base),
                    1 if has_atr else 0,
                    EVENT_SOURCE_VERSION_ANNOTATION,
                    "selected" if has_files else "missing_files",
                    None if has_files else "Sample WFDB files not found in data/sample/.",
                    now,
                    now,
                ),
            )


def get_recording_row(conn: sqlite3.Connection, recording_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM recordings WHERE recording_id = ?",
        (recording_id,),
    ).fetchone()
    return dict(row) if row is not None else None


def get_events_for_recording(conn: sqlite3.Connection, recording_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT * FROM events
        WHERE recording_id = ?
        ORDER BY time_seconds ASC, id ASC
        """,
        (recording_id,),
    ).fetchall()
    events: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
        events.append(item)
    return events


def get_report_row(conn: sqlite3.Connection, recording_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM reports WHERE recording_id = ?",
        (recording_id,),
    ).fetchone()
    if row is None:
        return None
    item = dict(row)
    item["validation"] = json.loads(item.pop("validation_json") or "{}")
    return item


def build_live_summary(conn: sqlite3.Connection, recording_id: str) -> dict[str, Any] | None:
    row = get_recording_row(conn, recording_id)
    if row is None or not row.get("source_json"):
        return None
    summary = json.loads(row["source_json"])
    events = get_events_for_recording(conn, recording_id)
    summary["events"] = events
    summary["events_extracted_count"] = len(events)
    summary["events_reviewed_count"] = sum(1 for e in events if e["review_status"] != "pending")
    summary["events_pending_count"] = sum(1 for e in events if e["review_status"] == "pending")
    non_beat_types = {"noisy_segment", "flagged_rhythm_event", "long_rr_interval"}
    flagged_beats = [e for e in events if e.get("type") not in non_beat_types]
    summary["unreviewed_flagged_beat_count"] = sum(
        1 for e in flagged_beats if e.get("review_status") == "pending"
    )

    report = get_report_row(conn, recording_id)
    if report:
        stale = report["source_json_hash"] != row.get("source_json_hash")
        summary["report_status"] = "requires_reprocessing" if stale else report["report_status"]
        summary["reviewer_comment"] = report["reviewer_comment"]
        summary["report_stale"] = stale
    else:
        summary["report_status"] = "pending_review"
        summary["report_stale"] = False
    return summary


def refresh_unreviewed_count(conn: sqlite3.Connection, recording_id: str) -> None:
    """Update only the 'unreviewed beats' number in the stored draft, keeping reviewer edits."""
    summary = build_live_summary(conn, recording_id)
    report = get_report_row(conn, recording_id)
    if summary is None or report is None:
        return
    count = str(summary.get("unreviewed_flagged_beat_count", 0))
    texts = []
    for column, patterns in (("english_text", EN_FIELD_PATTERNS), ("kannada_text", KN_FIELD_PATTERNS)):
        pattern = dict(patterns)["unreviewed_flagged_beat_count"]
        texts.append(re.sub(
            pattern,
            lambda m: m.string[m.start(0):m.start(1)] + count + m.string[m.end(1):m.end(0)],
            report[column],
            flags=re.IGNORECASE,
        ))
    conn.execute(
        "UPDATE reports SET english_text = ?, kannada_text = ? WHERE recording_id = ?",
        (*texts, recording_id),
    )


def process_recording(
    recording_id: str,
    max_flagged_events: int = 24,
    actor: str = "Research Reviewer",
) -> dict[str, Any]:
    """Load, preprocess, extract events/strips, compute stats, persist JSON & draft report."""
    with connect() as conn:
        row = get_recording_row(conn, recording_id)
        if row is None:
            raise KeyError(f"Recording '{recording_id}' not found.")

    record = load_recording_from_row(row)
    fs = float(record["sampling_frequency_hz"])
    signal = record["signal"]

    quality_info = estimate_signal_quality(signal, fs, window_seconds=2.0)
    extraction = extract_events_and_strips(
        record=record,
        quality_info=quality_info,
        max_flagged_events=max_flagged_events,
    )
    summary = calculate_statistics(record, extraction, quality_info)

    # Cache signal for fast interactive waveform zooming.
    _cache_signal(
        recording_id,
        {
            "signal": signal,
            "fs": fs,
            "units": record.get("units", "mV"),
            "lead_name": record.get("lead_name", "Lead 1"),
            "duration_seconds": summary["duration_seconds"],
        },
    )

    # Write verified JSON artifact to outputs/json/
    json_path = JSON_OUTPUT_DIR / f"{recording_id}.json"
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # Generate initial deterministic draft report directly from verified JSON.
    draft = generate_report_with_optional_llm(summary, use_llm=False, review_status="pending_review")
    now = utc_now_iso()

    with connect() as conn:
        conn.execute(
            """
            UPDATE recordings
            SET lead_name = ?,
                duration_seconds = ?,
                sampling_frequency_hz = ?,
                channel_count = ?,
                has_annotations = ?,
                evidence_source = ?,
                event_source_version = ?,
                signal_quality = ?,
                signal_quality_method = ?,
                processing_status = 'processed',
                error_message = NULL,
                source_json = ?,
                source_json_hash = ?,
                updated_at = ?
            WHERE recording_id = ?
            """,
            (
                summary["lead_name"],
                summary["duration_seconds"],
                summary["sampling_frequency_hz"],
                summary["channel_count"],
                1 if record["has_annotations"] else 0,
                summary["evidence_source"],
                summary["event_source_version"],
                summary["signal_quality"],
                summary["signal_quality_method"],
                json.dumps(summary, ensure_ascii=False),
                summary["source_json_hash"],
                now,
                recording_id,
            ),
        )

        # Replace extracted events, keeping the reviewer's decisions (matched by beat, not list position).
        saved = conn.execute(
            "SELECT sample, annotation_symbol, review_status, reviewer_comment, reviewed_at FROM events "
            "WHERE recording_id = ? AND (review_status != 'pending' OR reviewer_comment != '')",
            (recording_id,),
        ).fetchall()
        conn.execute("DELETE FROM events WHERE recording_id = ?", (recording_id,))
        for ev in extraction["events"]:
            conn.execute(
                """
                INSERT INTO events (
                    id, recording_id, type, label, annotation_symbol, sample,
                    time_seconds, end_time_seconds, confidence, evidence_source,
                    signal_quality, strip_path, review_status, reviewer_comment,
                    metadata_json, reviewed_at, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, 'pending', '', ?, NULL, ?)
                """,
                (
                    ev["id"],
                    recording_id,
                    ev["type"],
                    ev["label"],
                    ev["annotation_symbol"],
                    ev["sample"],
                    ev["time_seconds"],
                    ev["end_time_seconds"],
                    ev["evidence_source"],
                    ev["signal_quality"],
                    ev["strip_path"],
                    json.dumps(ev.get("metadata") or {}, ensure_ascii=False),
                    now,
                ),
            )

        # Clear reviewer_comment only? Keep existing comment if user edited, or reset via explicit UI.
        conn.execute(
            """
            INSERT INTO reports (
                recording_id, english_text, kannada_text, generator_mode,
                report_version, report_status, reviewer_comment, validation_json,
                source_json_hash, ai_summary, sent_at, llm_status, llm_provider_info, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, 'pending_review', '', ?, ?, ?, NULL, ?, ?, ?, ?)
            ON CONFLICT(recording_id) DO UPDATE SET
                english_text = excluded.english_text,
                kannada_text = excluded.kannada_text,
                generator_mode = excluded.generator_mode,
                report_version = excluded.report_version,
                report_status = 'pending_review',
                validation_json = excluded.validation_json,
                source_json_hash = excluded.source_json_hash,
                ai_summary = excluded.ai_summary,
                sent_at = NULL,
                llm_status = excluded.llm_status,
                llm_provider_info = excluded.llm_provider_info,
                updated_at = excluded.updated_at
            """,
            (
                recording_id,
                draft["english_text"],
                draft["kannada_text"],
                draft["generator_mode"],
                draft["report_version"],
                json.dumps(draft["validation"], ensure_ascii=False),
                summary["source_json_hash"],
                draft.get("ai_summary"),
                draft["llm_status"],
                draft["llm_provider_info"],
                now,
                now,
            ),
        )

        conn.executemany(
            "UPDATE events SET review_status = ?, reviewer_comment = ?, reviewed_at = ? "
            "WHERE recording_id = ? AND sample = ? AND annotation_symbol IS ?",
            [(r["review_status"], r["reviewer_comment"], r["reviewed_at"],
              recording_id, r["sample"], r["annotation_symbol"]) for r in saved],
        )
        refresh_unreviewed_count(conn, recording_id)

        log_audit(
            conn,
            action="recording_processed",
            recording_id=recording_id,
            actor=actor,
            details={
                "evidence_source": summary["evidence_source"],
                "event_source_version": summary["event_source_version"],
                "beats": summary["number_of_beats"],
                "flagged_total": summary["flagged_event_total"],
                "events_extracted": len(extraction["events"]),
                "source_json_hash": summary["source_json_hash"][:12],
                "validation_passed": draft["validation"]["passed"],
            },
        )
        return build_live_summary(conn, recording_id) or summary


def get_waveform_window(
    recording_id: str,
    start_s: float = 0.0,
    end_s: float = 15.0,
    max_points: int = 1600,
) -> dict[str, Any]:
    """Return a peak-preserving ECG waveform window plus in-range event markers."""
    cached = _SIGNAL_CACHE.get(recording_id)
    if cached is None:
        with connect() as conn:
            row = get_recording_row(conn, recording_id)
            if row is None:
                raise KeyError(f"Recording '{recording_id}' not found.")
        record = load_recording_from_row(row)
        cached = {
            "signal": record["signal"],
            "fs": float(record["sampling_frequency_hz"]),
            "units": record.get("units", "mV"),
            "lead_name": record.get("lead_name", "Lead 1"),
            "duration_seconds": round(float(len(record["signal"]) / float(record["sampling_frequency_hz"])), 2),
        }
        _cache_signal(recording_id, cached)

    points = slice_waveform_envelope(
        cached["signal"], cached["fs"], start_s=start_s, end_s=end_s, max_points=max_points
    )
    actual_start = points[0]["t"] if points else max(0.0, start_s)
    actual_end = points[-1]["t"] if points else min(cached["duration_seconds"], end_s)

    with connect() as conn:
        events = get_events_for_recording(conn, recording_id)
    markers = [
        {
            "id": ev["id"],
            "time_seconds": ev["time_seconds"],
            "label": ev["label"],
            "type": ev["type"],
            "review_status": ev["review_status"],
            "annotation_symbol": ev["annotation_symbol"],
        }
        for ev in events
        if actual_start <= ev["time_seconds"] <= actual_end
    ]

    return {
        "recording_id": recording_id,
        "lead_name": cached["lead_name"],
        "units": cached["units"],
        "sampling_frequency_hz": cached["fs"],
        "duration_seconds": cached["duration_seconds"],
        "start_seconds": actual_start,
        "end_seconds": actual_end,
        "points": points,
        "markers": markers,
    }


def ensure_event_strip(event_id: str) -> dict[str, Any]:
    """Return an event dict, rendering its PNG strip on demand if not pre-drawn."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        if row is None:
            raise KeyError(f"Event '{event_id}' not found.")
        event = dict(row)
        event["metadata"] = json.loads(event.pop("metadata_json") or "{}")
        existing_strip = event.get("strip_path")
        if existing_strip:
            strip_file = Path(existing_strip).name
            from ..config import STRIPS_DIR
            if (STRIPS_DIR / strip_file).exists():
                return event
        rec_row = get_recording_row(conn, event["recording_id"])
        if rec_row is None:
            raise KeyError(f"Recording '{event['recording_id']}' not found.")

    recording_id = event["recording_id"]
    cached = _SIGNAL_CACHE.get(recording_id)
    if cached is None:
        record = load_recording_from_row(rec_row)
        cached = {
            "signal": record["signal"],
            "fs": float(record["sampling_frequency_hz"]),
            "units": record.get("units", "mV"),
            "lead_name": record.get("lead_name", "Lead 1"),
            "duration_seconds": round(float(len(record["signal"]) / float(record["sampling_frequency_hz"])), 2),
        }
        _cache_signal(recording_id, cached)

    strip_url = render_event_strip_image(
        signal=cached["signal"],
        fs=cached["fs"],
        event=event,
        units=cached["units"],
    )
    with connect() as conn:
        conn.execute(
            "UPDATE events SET strip_path = ? WHERE id = ?",
            (strip_url, event_id),
        )
    event["strip_path"] = strip_url
    return event


def validate_existing_report(
    recording_id: str,
    english_text: str | None = None,
    kannada_text: str | None = None,
    actor: str = "Research Reviewer",
) -> dict[str, Any]:
    with connect() as conn:
        summary = build_live_summary(conn, recording_id)
        if summary is None:
            raise KeyError(f"Processed recording '{recording_id}' not found.")
        report = get_report_row(conn, recording_id)
        if report is None and (english_text is None or kannada_text is None):
            raise KeyError(f"Report for '{recording_id}' has not been generated yet.")
        en = english_text if english_text is not None else report["english_text"]
        kn = kannada_text if kannada_text is not None else report["kannada_text"]
        result = validate_bilingual_report(summary, en, kn)
        log_audit(
            conn,
            action="report_validated",
            recording_id=recording_id,
            actor=actor,
            details={
                "passed": result["passed"],
                "numeric_consistency_percent": result["numeric_consistency_percent"],
                "issues": result["issues"],
            },
        )
        return result
