"""ECG record loading utilities for bundled MIT-BIH samples and public uploads."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

import numpy as np
import wfdb

from ..config import SAMPLE_CATALOG, SAMPLE_DATA_DIR, UPLOADS_DIR


class ECGLoadError(ValueError):
    """Raised when an ECG file or record cannot be loaded or validated."""


def get_sample_catalog_item(recording_id: str) -> dict[str, Any] | None:
    for item in SAMPLE_CATALOG:
        if item["recording_id"] == recording_id or item["record_name"] == recording_id:
            return item
    return None


def _select_preferred_channel(sig_names: list[str] | None) -> tuple[int, str]:
    if not sig_names:
        return 0, "Lead 1"
    for preferred in ("MLII", "II", "V5", "V1"):
        for idx, name in enumerate(sig_names):
            if name and name.strip().upper() == preferred:
                return idx, name.strip()
    return 0, str(sig_names[0]).strip() or "Lead 1"


def load_wfdb_record(
    record_base_path: Path,
    recording_id: str,
    dataset_name: str,
    record_name: str,
) -> dict[str, Any]:
    """Load a local WFDB record (.hea/.dat + optional .atr) into a standard dict."""
    hea_path = record_base_path.with_suffix(".hea")
    dat_path = record_base_path.with_suffix(".dat")
    if not hea_path.exists() or not dat_path.exists():
        raise ECGLoadError(
            f"WFDB record '{record_name}' is incomplete or missing (.hea/.dat not found at {record_base_path.parent})."
        )

    try:
        record = wfdb.rdrecord(str(record_base_path))
    except Exception as exc:
        raise ECGLoadError(f"Failed to read WFDB record '{record_name}': {exc}") from exc

    if record.p_signal is None or record.p_signal.size == 0:
        raise ECGLoadError(f"WFDB record '{record_name}' contains no signal samples.")

    sig_matrix = np.asarray(record.p_signal, dtype=np.float64)
    if sig_matrix.ndim == 1:
        sig_matrix = sig_matrix[:, np.newaxis]

    channel_idx, lead_name = _select_preferred_channel(record.sig_name)
    signal = sig_matrix[:, channel_idx].copy()
    fs = float(record.fs)
    if fs <= 0 or not np.isfinite(fs):
        raise ECGLoadError(f"Invalid sampling frequency ({fs}) in record '{record_name}'.")

    nan_count = int(np.sum(~np.isfinite(signal)))
    if nan_count == len(signal):
        raise ECGLoadError(f"Record '{record_name}' contains only non-finite values.")

    if nan_count > 0:
        valid_idx = np.flatnonzero(np.isfinite(signal))
        signal = np.interp(np.arange(len(signal)), valid_idx, signal[valid_idx])

    annotation_samples = np.array([], dtype=np.int64)
    annotation_symbols: list[str] = []
    annotation_aux: list[str] = []
    has_annotations = False

    atr_path = record_base_path.with_suffix(".atr")
    if atr_path.exists():
        try:
            ann = wfdb.rdann(str(record_base_path), "atr")
            annotation_samples = np.asarray(ann.sample, dtype=np.int64)
            annotation_symbols = [str(s) for s in ann.symbol]
            annotation_aux = [
                str(n).strip().rstrip("\x00") for n in (ann.aux_note or [])
            ]
            if len(annotation_aux) < len(annotation_symbols):
                annotation_aux.extend([""] * (len(annotation_symbols) - len(annotation_aux)))
            has_annotations = len(annotation_samples) > 0
        except Exception:
            has_annotations = False

    units = "mV"
    if record.units and channel_idx < len(record.units) and record.units[channel_idx]:
        units = str(record.units[channel_idx])

    return {
        "recording_id": recording_id,
        "dataset": dataset_name,
        "record_name": record_name,
        "signal": signal,
        "sampling_frequency_hz": fs,
        "channel_count": int(sig_matrix.shape[1]),
        "channels": [str(name) for name in (record.sig_name or [lead_name])],
        "lead_name": lead_name,
        "units": units,
        "nan_samples_interpolated": nan_count,
        "has_annotations": has_annotations,
        "annotation_samples": annotation_samples,
        "annotation_symbols": annotation_symbols,
        "annotation_aux": annotation_aux,
        "file_path": str(record_base_path),
    }


def load_sample_record(recording_id: str) -> dict[str, Any]:
    item = get_sample_catalog_item(recording_id)
    if item is None:
        raise ECGLoadError(
            f"Unknown sample record '{recording_id}'. Choose one of: "
            + ", ".join(entry["recording_id"] for entry in SAMPLE_CATALOG)
        )
    base_path = SAMPLE_DATA_DIR / item["record_name"]
    return load_wfdb_record(
        record_base_path=base_path,
        recording_id=item["recording_id"],
        dataset_name=item["dataset"],
        record_name=item["record_name"],
    )


def load_csv_record(
    csv_path: Path,
    recording_id: str,
    sampling_frequency_hz: float,
    dataset_name: str = "Uploaded public CSV",
) -> dict[str, Any]:
    """Parse a single-lead public de-identified CSV ECG file with strict validation."""
    if not csv_path.exists():
        raise ECGLoadError(f"Uploaded CSV file not found: {csv_path.name}")
    if sampling_frequency_hz <= 0 or sampling_frequency_hz > 5000:
        raise ECGLoadError("Sampling frequency must be between 1 and 5000 Hz.")

    raw_bytes = csv_path.read_bytes()
    if not raw_bytes:
        raise ECGLoadError("Uploaded CSV file is empty.")
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ECGLoadError("CSV file must be UTF-8 encoded plain text.") from exc

    reader = csv.reader(io.StringIO(text))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if len(rows) < 10:
        raise ECGLoadError("CSV file has too few rows to represent an ECG recording.")

    first_row = [cell.strip() for cell in rows[0]]
    has_header = False
    try:
        [float(c) for c in first_row]
    except ValueError:
        has_header = True

    data_rows = rows[1:] if has_header else rows
    headers = first_row if has_header else [f"col_{i}" for i in range(len(first_row))]
    if not data_rows:
        raise ECGLoadError("CSV file contains a header but no numeric ECG samples.")

    # Choose signal column: prefer explicit ecg/signal/lead/mlii column, else second col if first looks like time.
    signal_col_idx: int | None = None
    lower_headers = [h.lower() for h in headers]
    for keyword in ("ecg", "mlii", "signal", "lead", "mv", "amp", "value"):
        for idx, h in enumerate(lower_headers):
            if keyword in h and "time" not in h and "sample" not in h:
                signal_col_idx = idx
                break
        if signal_col_idx is not None:
            break
    if signal_col_idx is None:
        if len(headers) >= 2 and any(k in lower_headers[0] for k in ("time", "sec", "sample", "index")):
            signal_col_idx = 1
        elif len(headers) >= 2:
            signal_col_idx = 1
        else:
            signal_col_idx = 0

    values: list[float] = []
    bad_rows = 0
    for row in data_rows:
        if signal_col_idx >= len(row):
            bad_rows += 1
            continue
        raw_val = row[signal_col_idx].strip()
        if not raw_val:
            bad_rows += 1
            continue
        try:
            values.append(float(raw_val))
        except ValueError:
            bad_rows += 1

    if len(values) < int(sampling_frequency_hz * 2):
        raise ECGLoadError(
            f"CSV must contain at least 2 seconds ({int(sampling_frequency_hz * 2)} samples) of numeric ECG data. "
            f"Found {len(values)} valid numeric samples ({bad_rows} invalid rows)."
        )

    signal = np.asarray(values, dtype=np.float64)
    nan_count = int(np.sum(~np.isfinite(signal)))
    if nan_count == len(signal):
        raise ECGLoadError("CSV ECG column contains only NaN or infinite values.")
    if nan_count > 0:
        valid_idx = np.flatnonzero(np.isfinite(signal))
        signal = np.interp(np.arange(len(signal)), valid_idx, signal[valid_idx])

    lead_name = headers[signal_col_idx] if has_header else "Lead 1"
    return {
        "recording_id": recording_id,
        "dataset": dataset_name,
        "record_name": csv_path.stem,
        "signal": signal,
        "sampling_frequency_hz": float(sampling_frequency_hz),
        "channel_count": 1,
        "channels": [lead_name],
        "lead_name": lead_name,
        "units": "mV",
        "nan_samples_interpolated": nan_count,
        "has_annotations": False,
        "annotation_samples": np.array([], dtype=np.int64),
        "annotation_symbols": [],
        "annotation_aux": [],
        "file_path": str(csv_path),
    }


def load_recording_from_row(row: dict[str, Any]) -> dict[str, Any]:
    """Dispatch loader using the stored SQLite recordings row."""
    source_type = row["source_type"]
    recording_id = row["recording_id"]
    if source_type == "sample":
        return load_sample_record(recording_id)
    if source_type == "uploaded_wfdb":
        base = Path(row["file_path"])
        return load_wfdb_record(
            record_base_path=base,
            recording_id=recording_id,
            dataset_name=row["dataset"],
            record_name=row["record_name"],
        )
    if source_type == "uploaded_csv":
        return load_csv_record(
            csv_path=Path(row["file_path"]),
            recording_id=recording_id,
            sampling_frequency_hz=float(row["sampling_frequency_hz"]),
            dataset_name=row["dataset"],
        )
    raise ECGLoadError(f"Unsupported recording source_type '{source_type}'.")


def save_uploaded_wfdb_dir(recording_id: str) -> Path:
    dest = UPLOADS_DIR / recording_id
    dest.mkdir(parents=True, exist_ok=True)
    return dest
