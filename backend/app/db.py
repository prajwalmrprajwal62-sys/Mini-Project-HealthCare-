"""SQLite persistence layer for recordings, events, reports, and audit trail."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_db_path() -> Path:
    return DB_PATH


@contextmanager
def connect(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    with connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS recordings (
                recording_id TEXT PRIMARY KEY,
                dataset TEXT NOT NULL,
                record_name TEXT NOT NULL,
                source_type TEXT NOT NULL,
                file_path TEXT,
                lead_name TEXT,
                duration_seconds REAL,
                sampling_frequency_hz REAL,
                channel_count INTEGER,
                has_annotations INTEGER NOT NULL DEFAULT 0,
                evidence_source TEXT NOT NULL,
                event_source_version TEXT NOT NULL,
                signal_quality REAL,
                signal_quality_method TEXT,
                processing_status TEXT NOT NULL DEFAULT 'selected',
                error_message TEXT,
                source_json TEXT,
                source_json_hash TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY,
                recording_id TEXT NOT NULL,
                type TEXT NOT NULL,
                label TEXT NOT NULL,
                annotation_symbol TEXT,
                sample INTEGER NOT NULL,
                time_seconds REAL NOT NULL,
                end_time_seconds REAL,
                confidence REAL,
                evidence_source TEXT NOT NULL,
                signal_quality TEXT NOT NULL,
                strip_path TEXT,
                review_status TEXT NOT NULL DEFAULT 'pending',
                reviewer_comment TEXT NOT NULL DEFAULT '',
                metadata_json TEXT,
                reviewed_at TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (recording_id) REFERENCES recordings(recording_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS reports (
                recording_id TEXT PRIMARY KEY,
                english_text TEXT NOT NULL,
                kannada_text TEXT NOT NULL,
                generator_mode TEXT NOT NULL,
                report_version TEXT NOT NULL,
                report_status TEXT NOT NULL DEFAULT 'pending_review',
                reviewer_comment TEXT NOT NULL DEFAULT '',
                validation_json TEXT,
                source_json_hash TEXT NOT NULL,
                ai_summary TEXT,
                sent_at TEXT,
                llm_status TEXT NOT NULL DEFAULT 'not_requested',
                llm_provider_info TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (recording_id) REFERENCES recordings(recording_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recording_id TEXT,
                event_id TEXT,
                action TEXT NOT NULL,
                actor TEXT NOT NULL DEFAULT 'Research Reviewer',
                details_json TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        # Idempotent migration for existing local SQLite databases created before ai_summary existed.
        cols = {
            r["name"] for r in conn.execute("PRAGMA table_info(reports)").fetchall()
        }
        if "ai_summary" not in cols:
            conn.execute("ALTER TABLE reports ADD COLUMN ai_summary TEXT")
        if "sent_at" not in cols:
            conn.execute("ALTER TABLE reports ADD COLUMN sent_at TEXT")


def log_audit(
    conn: sqlite3.Connection,
    action: str,
    recording_id: str | None = None,
    event_id: str | None = None,
    details: dict[str, Any] | None = None,
    actor: str = "Research Reviewer",
) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (recording_id, event_id, action, actor, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            recording_id,
            event_id,
            action,
            actor,
            json.dumps(details or {}, ensure_ascii=False),
            utc_now_iso(),
        ),
    )
