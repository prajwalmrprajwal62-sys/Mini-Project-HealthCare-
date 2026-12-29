"""FastAPI endpoints implementing the CardioReport-Kannada backend contract."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from .. import config
from ..db import connect, log_audit, utc_now_iso
from ..models.schemas import (
    EventReviewRequest,
    GenerateReportRequest,
    ReportActionRequest,
    SaveReportRequest,
    SelectRecordingRequest,
    ValidateReportRequest,
)
from ..services.data_loader import (
    ECGLoadError,
    load_csv_record,
    load_wfdb_record,
    save_uploaded_wfdb_dir,
)
from ..services.kannada_templates import BILINGUAL_GLOSSARY
from ..services.llm_report_service import (
    generate_report_with_optional_llm,
    get_llm_config_status,
)
from ..services.pdf_export import build_print_html, export_report_pdf
from ..services.pipeline import (
    build_live_summary,
    ensure_event_strip,
    get_events_for_recording,
    get_recording_row,
    get_report_row,
    get_waveform_window,
    process_recording,
    refresh_unreviewed_count,
    validate_existing_report,
)
from ..services.report_validator import validate_bilingual_report

router = APIRouter(prefix="/api")

_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9_-]+")
_ROLE_ACTORS = {
    "technician": "Technician",
    "cardiologist": "Cardiologist",
}


def _get_demo_role(request: Request) -> tuple[str | None, str]:
    """Read optional X-Demo-Role header. Absent header keeps legacy behavior."""
    raw = (request.headers.get("X-Demo-Role") or "").strip().lower()
    if not raw:
        return None, "Research Reviewer"
    if raw not in _ROLE_ACTORS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid X-Demo-Role '{raw}'. Expected 'technician' or 'cardiologist'.",
        )
    return raw, _ROLE_ACTORS[raw]


def _is_report_approved(conn: Any, recording_id: str) -> bool:
    row = conn.execute(
        "SELECT report_status FROM reports WHERE recording_id = ?",
        (recording_id,),
    ).fetchone()
    return row is not None and row["report_status"] == "approved"


def _require_cardiologist(role: str | None, action_label: str) -> None:
    if role == "technician":
        raise HTTPException(
            status_code=403,
            detail=f"Only the cardiologist can {action_label}.",
        )


def _block_technician_if_approved(conn: Any, role: str | None, recording_id: str) -> None:
    if role == "technician" and _is_report_approved(conn, recording_id):
        raise HTTPException(
            status_code=403,
            detail="Report is approved. Only the cardiologist can change this recording.",
        )


def _safe_slug(name: str) -> str:
    stem = _SAFE_STEM_RE.sub("_", Path(name).stem).strip("_")
    return stem[:32] or "record"


@router.get("/health")
def health() -> dict[str, Any]:
    with connect() as conn:
        rec_count = conn.execute("SELECT COUNT(*) FROM recordings").fetchone()[0]
        processed_count = conn.execute(
            "SELECT COUNT(*) FROM recordings WHERE processing_status = 'processed'"
        ).fetchone()[0]
    return {
        "status": "ok",
        "app_name": config.APP_NAME,
        "version": config.APP_VERSION_LABEL,
        "safety_statement": config.SAFETY_STATEMENT_EN,
        "storage": "sqlite",
        "allow_upload": config.ALLOW_UPLOAD,
        "recordings_registered": rec_count,
        "recordings_processed": processed_count,
        "llm": get_llm_config_status(),
    }


@router.get("/datasets")
def get_datasets() -> dict[str, Any]:
    bundled_ids = [item["recording_id"] for item in config.SAMPLE_CATALOG]
    eval_path = config.OUTPUTS_DIR / "eval.json"
    evaluation = None
    if eval_path.exists():
        try:
            evaluation = json.loads(eval_path.read_text(encoding="utf-8"))
        except Exception:
            evaluation = None
    return {
        "notice": "Public research data only. No SJICSR or hospital patient data is included.",
        "datasets": [
            {
                "id": "mitdb",
                "name": "MIT-BIH Arrhythmia Database v1.0.0",
                "status": "Bundled locally (4 demonstration records)",
                "records_total": 48,
                "records_used": bundled_ids,
                "sampling_frequency_hz": 360,
                "duration": "~30 minutes per record",
                "channels": "2 channels (MLII and V5/V1/V2/V4)",
                "annotations": "Verified beat and rhythm annotations (.atr)",
                "license": "ODC-By 1.0",
                "intended_use": (
                    "Initial offline algorithm and reporting-layer testing. "
                    "Not a 24-hour Holter recording."
                ),
                "source_url": "https://physionet.org/content/mitdb/1.0.0/",
            },
            {
                "id": "ltafdb",
                "name": "Long-Term AF Database v1.0.0",
                "status": "Reference only (not bundled in v0.1)",
                "records_total": 84,
                "records_used": [],
                "sampling_frequency_hz": 128,
                "duration": "24 to 25 hours per record",
                "channels": "2 ECG channels",
                "annotations": "Rhythm and beat annotations (verify target labels before use)",
                "license": "ODC-By 1.0",
                "intended_use": (
                    "Future extension for longer ambulatory rhythm reporting after annotation verification."
                ),
                "source_url": "https://physionet.org/content/ltafdb/1.0.0/",
            },
        ],
        "glossary": BILINGUAL_GLOSSARY,
        "evaluation": evaluation,
        "system": {
            "app_version": config.APP_VERSION_LABEL,
            "pipeline": "ECG input → preprocessing → event extraction → verified JSON → report → reviewer approval",
            "event_source_annotation": config.EVENT_SOURCE_VERSION_ANNOTATION,
            "event_source_fallback": config.EVENT_SOURCE_VERSION_PEAK,
            "report_generator_version": config.REPORT_GENERATOR_VERSION,
            "llm": get_llm_config_status(),
            "storage": "Local SQLite (backend/cardioreport.db)",
        },
    }


@router.get("/recordings")
def list_recordings() -> dict[str, Any]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM recordings ORDER BY source_type ASC, recording_id ASC"
        ).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            rec = dict(row)
            rec.pop("source_json", None)
            events_stats = conn.execute(
                """
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN review_status != 'pending' THEN 1 ELSE 0 END) AS reviewed
                FROM events WHERE recording_id = ?
                """,
                (rec["recording_id"],),
            ).fetchone()
            rep = conn.execute(
                "SELECT report_status, source_json_hash, sent_at FROM reports WHERE recording_id = ?",
                (rec["recording_id"],),
            ).fetchone()
            rec["events_extracted_count"] = int(events_stats["total"] or 0)
            rec["events_reviewed_count"] = int(events_stats["reviewed"] or 0)
            if rep:
                stale = rep["source_json_hash"] != rec.get("source_json_hash")
                rec["report_status"] = "requires_reprocessing" if stale else rep["report_status"]
                rec["sent_at"] = rep["sent_at"]
            else:
                rec["report_status"] = "pending_review"
                rec["sent_at"] = None
            catalog_match = next(
                (c for c in config.SAMPLE_CATALOG if c["recording_id"] == rec["recording_id"]),
                None,
            )
            rec["description"] = catalog_match["description"] if catalog_match else "Uploaded public de-identified ECG file."
            rec["is_long_term_holter"] = catalog_match["is_long_term_holter"] if catalog_match else False
            items.append(rec)
    return {"recordings": items}


@router.post("/recordings/select")
def select_recording(body: SelectRecordingRequest, request: Request) -> dict[str, Any]:
    _, actor = _get_demo_role(request)
    with connect() as conn:
        row = get_recording_row(conn, body.recording_id)
        if row is None:
            raise HTTPException(status_code=404, detail=f"Recording '{body.recording_id}' not found.")
        log_audit(conn, action="recording_selected", recording_id=body.recording_id, actor=actor)
        summary = build_live_summary(conn, body.recording_id)
        row.pop("source_json", None)
        return {"recording": row, "summary": summary}


@router.post("/recordings/upload")
async def upload_recording(
    request: Request,
    files: list[UploadFile] = File(...),
    sampling_frequency_hz: float = Form(360.0),
    dataset_label: str = Form("Uploaded public de-identified ECG"),
) -> dict[str, Any]:
    _, actor = _get_demo_role(request)
    if not config.ALLOW_UPLOAD:
        raise HTTPException(
            status_code=403,
            detail="Uploads work in the local version only.",
        )
    if not files:
        raise HTTPException(status_code=400, detail="No file uploaded.")

    suffix_map: dict[str, UploadFile] = {}
    for upload in files:
        if not upload.filename:
            continue
        ext = Path(upload.filename).suffix.lower()
        if ext not in {".csv", ".hea", ".dat", ".atr"}:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Unsupported file type '{ext or 'unknown'}'. Upload a single-lead .csv file "
                    "or WFDB .hea + .dat files (optional .atr)."
                ),
            )
        suffix_map[ext] = upload

    if not suffix_map:
        raise HTTPException(status_code=400, detail="Uploaded files have invalid filenames.")

    short_id = uuid.uuid4().hex[:6]
    now = utc_now_iso()

    try:
        if ".csv" in suffix_map:
            csv_file = suffix_map[".csv"]
            slug = _safe_slug(csv_file.filename or "ecg")
            recording_id = f"csv_{slug}_{short_id}"
            dest_dir = save_uploaded_wfdb_dir(recording_id)
            dest_path = dest_dir / f"{slug}.csv"
            content = await csv_file.read()
            if len(content) > 25 * 1024 * 1024:
                raise HTTPException(status_code=400, detail="Uploaded file exceeds 25 MB limit.")
            dest_path.write_bytes(content)

            # Validate immediately before registering.
            loaded = load_csv_record(
                csv_path=dest_path,
                recording_id=recording_id,
                sampling_frequency_hz=sampling_frequency_hz,
                dataset_name=dataset_label.strip() or "Uploaded public CSV",
            )
            source_type = "uploaded_csv"
            file_path_str = str(dest_path)
            record_name = loaded["record_name"]
            has_annotations = 0
            evidence_source = "signal_peak_detector"
            ev_version = config.EVENT_SOURCE_VERSION_PEAK
            fs_val = loaded["sampling_frequency_hz"]
            ch_count = loaded["channel_count"]
            dur_s = round(len(loaded["signal"]) / fs_val, 2)
        else:
            if ".hea" not in suffix_map or ".dat" not in suffix_map:
                raise HTTPException(
                    status_code=400,
                    detail="WFDB uploads require both .hea and .dat files (optional .atr).",
                )
            slug = _safe_slug(suffix_map[".hea"].filename or "wfdb_record")
            recording_id = f"wfdb_{slug}_{short_id}"
            dest_dir = save_uploaded_wfdb_dir(recording_id)
            for ext in (".hea", ".dat", ".atr"):
                if ext not in suffix_map:
                    continue
                content = await suffix_map[ext].read()
                if len(content) > 25 * 1024 * 1024:
                    raise HTTPException(status_code=400, detail=f"File {ext} exceeds 25 MB limit.")
                (dest_dir / f"{slug}{ext}").write_bytes(content)

            base_path = dest_dir / slug
            loaded = load_wfdb_record(
                record_base_path=base_path,
                recording_id=recording_id,
                dataset_name=dataset_label.strip() or "Uploaded public WFDB",
                record_name=slug,
            )
            source_type = "uploaded_wfdb"
            file_path_str = str(base_path)
            record_name = slug
            has_annotations = 1 if loaded["has_annotations"] else 0
            evidence_source = "public_annotation" if has_annotations else "signal_peak_detector"
            ev_version = (
                config.EVENT_SOURCE_VERSION_ANNOTATION
                if has_annotations
                else config.EVENT_SOURCE_VERSION_PEAK
            )
            fs_val = loaded["sampling_frequency_hz"]
            ch_count = loaded["channel_count"]
            dur_s = round(len(loaded["signal"]) / fs_val, 2)
    except ECGLoadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    with connect() as conn:
        conn.execute(
            """
            INSERT INTO recordings (
                recording_id, dataset, record_name, source_type, file_path,
                lead_name, duration_seconds, sampling_frequency_hz, channel_count,
                has_annotations, evidence_source, event_source_version,
                processing_status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'selected', ?, ?)
            """,
            (
                recording_id,
                loaded["dataset"],
                record_name,
                source_type,
                file_path_str,
                loaded["lead_name"],
                dur_s,
                fs_val,
                ch_count,
                has_annotations,
                evidence_source,
                ev_version,
                now,
                now,
            ),
        )
        log_audit(
            conn,
            action="recording_uploaded",
            recording_id=recording_id,
            actor=actor,
            details={"source_type": source_type, "duration_seconds": dur_s, "fs": fs_val},
        )

    summary = process_recording(recording_id, actor=actor)
    return {"recording_id": recording_id, "summary": summary}


@router.post("/recordings/{recording_id}/process")
def run_processing(recording_id: str, request: Request) -> dict[str, Any]:
    role, actor = _get_demo_role(request)
    with connect() as conn:
        _block_technician_if_approved(conn, role, recording_id)
    try:
        summary = process_recording(recording_id, actor=actor)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ECGLoadError as exc:
        with connect() as conn:
            conn.execute(
                "UPDATE recordings SET processing_status = 'error', error_message = ?, updated_at = ? WHERE recording_id = ?",
                (str(exc), utc_now_iso(), recording_id),
            )
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"summary": summary}


@router.get("/recordings/{recording_id}/summary")
def get_summary(recording_id: str) -> dict[str, Any]:
    with connect() as conn:
        row = get_recording_row(conn, recording_id)
        if row is None:
            raise HTTPException(status_code=404, detail=f"Recording '{recording_id}' not found.")
        summary = build_live_summary(conn, recording_id)
        if summary is None:
            raise HTTPException(
                status_code=409,
                detail=f"Recording '{recording_id}' has not been processed yet. Call POST /api/recordings/{recording_id}/process first.",
            )
        return summary


@router.get("/recordings/{recording_id}/waveform")
def get_waveform(
    recording_id: str,
    start_s: float = Query(0.0, ge=0.0),
    end_s: float = Query(15.0, gt=0.0),
    max_points: int = Query(1600, ge=200, le=4000),
) -> dict[str, Any]:
    if end_s <= start_s:
        raise HTTPException(status_code=400, detail="end_s must be greater than start_s.")
    try:
        return get_waveform_window(recording_id, start_s=start_s, end_s=end_s, max_points=max_points)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ECGLoadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/recordings/{recording_id}/events")
def list_recording_events(
    recording_id: str,
    offset: int = Query(0, ge=0),
    limit: int | None = Query(None, ge=1, le=2000),
    status: str | None = Query(None),
) -> dict[str, Any]:
    with connect() as conn:
        row = get_recording_row(conn, recording_id)
        if row is None:
            raise HTTPException(status_code=404, detail=f"Recording '{recording_id}' not found.")
        all_events = get_events_for_recording(conn, recording_id)
        filtered = (
            [e for e in all_events if e["review_status"] == status]
            if status and status != "all"
            else all_events
        )
        paged = filtered[offset : offset + limit] if limit is not None else filtered[offset:]
        return {
            "recording_id": recording_id,
            "evidence_source": row["evidence_source"],
            "event_source_version": row["event_source_version"],
            "events": paged,
            "total": len(filtered),
            "offset": offset,
            "limit": limit,
            "counts": {
                "total": len(all_events),
                "pending": sum(1 for e in all_events if e["review_status"] == "pending"),
                "reviewed": sum(1 for e in all_events if e["review_status"] != "pending"),
                "strips_predrawn": sum(1 for e in all_events if e.get("strip_path")),
            },
        }


@router.get("/events/{event_id}")
def get_event_detail(event_id: str) -> dict[str, Any]:
    try:
        return ensure_event_strip(event_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ECGLoadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/events/{event_id}/review")
def review_event(event_id: str, body: EventReviewRequest, request: Request) -> dict[str, Any]:
    role, actor = _get_demo_role(request)
    now = utc_now_iso()
    with connect() as conn:
        existing = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail=f"Event '{event_id}' not found.")
        _block_technician_if_approved(conn, role, existing["recording_id"])
        conn.execute(
            """
            UPDATE events
            SET review_status = ?, reviewer_comment = ?, reviewed_at = ?
            WHERE id = ?
            """,
            (body.review_status, body.reviewer_comment.strip(), now, event_id),
        )
        # Never leave a report "approved" after an underlying event decision changes.
        rep_row = conn.execute(
            "SELECT report_status FROM reports WHERE recording_id = ?",
            (existing["recording_id"],),
        ).fetchone()
        report_reset = False
        if rep_row is not None and rep_row["report_status"] == "approved":
            conn.execute(
                "UPDATE reports SET report_status = 'pending_review', updated_at = ? WHERE recording_id = ?",
                (now, existing["recording_id"]),
            )
            log_audit(
                conn,
                action="report_reset_after_event_review",
                recording_id=existing["recording_id"],
                event_id=event_id,
                actor=actor,
                details={"previous_status": "approved", "new_status": "pending_review"},
            )
            report_reset = True
        log_audit(
            conn,
            action="event_reviewed",
            recording_id=existing["recording_id"],
            event_id=event_id,
            actor=actor,
            details={
                "review_status": body.review_status,
                "comment_present": bool(body.reviewer_comment.strip()),
                "report_reset_to_pending": report_reset,
            },
        )
        refresh_unreviewed_count(conn, existing["recording_id"])
        updated = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        item = dict(updated)
        item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
        return {"event": item, "report_reset_to_pending": report_reset}


@router.get("/reports/{recording_id}")
def get_report(recording_id: str) -> dict[str, Any]:
    with connect() as conn:
        summary = build_live_summary(conn, recording_id)
        if summary is None:
            raise HTTPException(status_code=404, detail=f"Processed recording '{recording_id}' not found.")
        report = get_report_row(conn, recording_id)
        if report is None:
            raise HTTPException(status_code=404, detail=f"Report for '{recording_id}' not generated yet.")
        stale = report["source_json_hash"] != summary.get("source_json_hash")
        report["stale"] = stale
        if stale:
            report["report_status"] = "requires_reprocessing"
        audit_rows = conn.execute(
            """
            SELECT id, action, actor, event_id, details_json, created_at
            FROM audit_logs
            WHERE recording_id = ?
            ORDER BY id DESC
            LIMIT 40
            """,
            (recording_id,),
        ).fetchall()
        audit = [
            {
                "id": r["id"],
                "action": r["action"],
                "actor": r["actor"],
                "event_id": r["event_id"],
                "details": json.loads(r["details_json"] or "{}"),
                "created_at": r["created_at"],
            }
            for r in audit_rows
        ]
        return {
            "report": report,
            "summary": summary,
            "audit_trail": audit,
            "llm": get_llm_config_status(),
        }


@router.post("/reports/{recording_id}/generate")
def generate_report(recording_id: str, body: GenerateReportRequest, request: Request) -> dict[str, Any]:
    role, actor = _get_demo_role(request)
    with connect() as conn:
        _block_technician_if_approved(conn, role, recording_id)
        summary = build_live_summary(conn, recording_id)
        if summary is None:
            raise HTTPException(status_code=404, detail=f"Processed recording '{recording_id}' not found.")

    generated = generate_report_with_optional_llm(
        summary,
        use_llm=body.use_llm,
        review_status="pending_review",
    )
    now = utc_now_iso()

    with connect() as conn:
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
                generated["english_text"],
                generated["kannada_text"],
                generated["generator_mode"],
                generated["report_version"],
                json.dumps(generated["validation"], ensure_ascii=False),
                summary["source_json_hash"],
                generated.get("ai_summary"),
                generated["llm_status"],
                generated["llm_provider_info"],
                now,
                now,
            ),
        )
        log_audit(
            conn,
            action="report_generated",
            recording_id=recording_id,
            actor=actor,
            details={
                "generator_mode": generated["generator_mode"],
                "use_llm_requested": body.use_llm,
                "llm_status": generated["llm_status"],
                "llm_latency_ms": generated.get("llm_latency_ms"),
                "validation_passed": generated["validation"]["passed"],
            },
        )
        report = get_report_row(conn, recording_id)
    return {"report": report, "validation": generated["validation"]}


@router.post("/reports/{recording_id}/send")
def send_to_cardiologist(recording_id: str, body: ReportActionRequest, request: Request) -> dict[str, Any]:
    role, actor = _get_demo_role(request)
    if role == "cardiologist":
        raise HTTPException(
            status_code=403,
            detail="Only the technician can send a report to the cardiologist.",
        )
    with connect() as conn:
        report = get_report_row(conn, recording_id)
        if report is None:
            raise HTTPException(status_code=404, detail=f"Report for '{recording_id}' not found.")
        if report["report_status"] == "approved":
            raise HTTPException(
                status_code=403,
                detail="Report is approved. Only the cardiologist can change this recording.",
            )
        if report["report_status"] == "requires_reprocessing":
            raise HTTPException(status_code=409, detail="Marked for reprocessing. Reprocess the record first.")
        now = utc_now_iso()
        comment = body.reviewer_comment.strip() or report["reviewer_comment"]
        conn.execute(
            """
            UPDATE reports
            SET sent_at = ?, reviewer_comment = ?, updated_at = ?
            WHERE recording_id = ?
            """,
            (now, comment, now, recording_id),
        )
        log_audit(
            conn,
            action="report_sent_to_cardiologist",
            recording_id=recording_id,
            actor=actor,
            details={"sent_at": now, "comment": comment},
        )
        updated = get_report_row(conn, recording_id)
    return {"report": updated}


@router.post("/reports/{recording_id}/save")
def save_report_draft(recording_id: str, body: SaveReportRequest, request: Request) -> dict[str, Any]:
    role, actor = _get_demo_role(request)
    _require_cardiologist(role, "edit report text")
    with connect() as conn:
        summary = build_live_summary(conn, recording_id)
        if summary is None:
            raise HTTPException(status_code=404, detail=f"Processed recording '{recording_id}' not found.")
        report = get_report_row(conn, recording_id)
        if report is None:
            raise HTTPException(status_code=404, detail=f"Report for '{recording_id}' not found.")
        validation = validate_bilingual_report(summary, body.english_text, body.kannada_text)
        now = utc_now_iso()
        conn.execute(
            """
            UPDATE reports
            SET english_text = ?,
                kannada_text = ?,
                reviewer_comment = ?,
                report_status = 'edited_by_reviewer',
                validation_json = ?,
                updated_at = ?
            WHERE recording_id = ?
            """,
            (
                body.english_text,
                body.kannada_text,
                body.reviewer_comment.strip(),
                json.dumps(validation, ensure_ascii=False),
                now,
                recording_id,
            ),
        )
        log_audit(
            conn,
            action="report_edited",
            recording_id=recording_id,
            actor=actor,
            details={
                "validation_passed": validation["passed"],
                "numeric_consistency_percent": validation["numeric_consistency_percent"],
                "issues": validation["issues"],
            },
        )
        updated = get_report_row(conn, recording_id)
    return {"report": updated, "validation": validation}


@router.post("/reports/{recording_id}/validate")
def validate_report(
    recording_id: str,
    request: Request,
    body: ValidateReportRequest | None = None,
) -> dict[str, Any]:
    _, actor = _get_demo_role(request)
    try:
        res = validate_existing_report(
            recording_id,
            english_text=body.english_text if body else None,
            kannada_text=body.kannada_text if body else None,
            actor=actor,
        )
        return {"validation": res}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/reports/{recording_id}/approve")
def approve_report(recording_id: str, body: ReportActionRequest, request: Request) -> dict[str, Any]:
    role, actor = _get_demo_role(request)
    _require_cardiologist(role, "approve reports")
    with connect() as conn:
        summary = build_live_summary(conn, recording_id)
        report = get_report_row(conn, recording_id)
        if summary is None or report is None:
            raise HTTPException(status_code=404, detail=f"Report for '{recording_id}' not found.")
        if report["report_status"] == "requires_reprocessing":
            raise HTTPException(status_code=409, detail="Marked for reprocessing. Reprocess the record first.")
        if report["source_json_hash"] != summary.get("source_json_hash"):
            raise HTTPException(
                status_code=409,
                detail="Source JSON changed after report generation. Regenerate the draft before approving.",
            )
        validation = validate_bilingual_report(summary, report["english_text"], report["kannada_text"])
        if not validation["passed"]:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Cannot approve report while validation issues exist: "
                    + "; ".join(validation["issues"])
                ),
            )
        now = utc_now_iso()
        comment = body.reviewer_comment.strip() or report["reviewer_comment"]
        conn.execute(
            """
            UPDATE reports
            SET report_status = 'approved',
                reviewer_comment = ?,
                validation_json = ?,
                updated_at = ?
            WHERE recording_id = ?
            """,
            (comment, json.dumps(validation, ensure_ascii=False), now, recording_id),
        )
        log_audit(
            conn,
            action="report_approved",
            recording_id=recording_id,
            actor=actor,
            details={
                "note": "Simulated research-prototype approval by reviewer.",
                "comment": comment,
                "unreviewed_flagged_beats_at_approval": summary.get("unreviewed_flagged_beat_count", 0),
            },
        )
        updated = get_report_row(conn, recording_id)
    return {"report": updated}


@router.post("/reports/{recording_id}/request-review")
def request_further_review(
    recording_id: str,
    body: ReportActionRequest,
    request: Request,
    reprocess: bool = Query(False),
) -> dict[str, Any]:
    role, actor = _get_demo_role(request)
    _require_cardiologist(role, "send reports back or mark for reprocessing")
    new_status = "requires_reprocessing" if reprocess else "pending_review"
    with connect() as conn:
        report = get_report_row(conn, recording_id)
        if report is None:
            raise HTTPException(status_code=404, detail=f"Report for '{recording_id}' not found.")
        now = utc_now_iso()
        comment = body.reviewer_comment.strip() or report["reviewer_comment"]
        conn.execute(
            """
            UPDATE reports
            SET report_status = ?, reviewer_comment = ?, sent_at = NULL, updated_at = ?
            WHERE recording_id = ?
            """,
            (new_status, comment, now, recording_id),
        )
        log_audit(
            conn,
            action="report_marked_reprocessing" if reprocess else "report_sent_back_to_technician",
            recording_id=recording_id,
            actor=actor,
            details={"comment": comment, "new_status": new_status},
        )
        updated = get_report_row(conn, recording_id)
    return {"report": updated}


@router.get("/reports/{recording_id}/html", response_class=HTMLResponse)
def get_report_html(recording_id: str) -> HTMLResponse:
    with connect() as conn:
        summary = build_live_summary(conn, recording_id)
        report = get_report_row(conn, recording_id)
        if summary is None or report is None:
            raise HTTPException(status_code=404, detail=f"Report for '{recording_id}' not found.")
        events = get_events_for_recording(conn, recording_id)
    return HTMLResponse(content=build_print_html(summary, report, events))


@router.get("/reports/{recording_id}/pdf")
def download_report_pdf(recording_id: str, request: Request) -> FileResponse:
    _, actor = _get_demo_role(request)
    with connect() as conn:
        summary = build_live_summary(conn, recording_id)
        report = get_report_row(conn, recording_id)
        if summary is None or report is None:
            raise HTTPException(status_code=404, detail=f"Report for '{recording_id}' not found.")
        events = get_events_for_recording(conn, recording_id)
        try:
            _, pdf_path = export_report_pdf(summary, report, events)
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=f"PDF export unavailable: {exc}",
            ) from exc
        log_audit(
            conn,
            action="pdf_exported",
            recording_id=recording_id,
            actor=actor,
            details={"pdf_bytes": pdf_path.stat().st_size},
        )
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"CardioReport_{recording_id}.pdf",
    )
