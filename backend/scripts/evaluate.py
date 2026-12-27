"""Evaluate a simple premature-beat RR-timing rule on MIT-BIH Arrhythmia Database (DS1 -> DS2).

Usage:
    python backend/scripts/evaluate.py

Notes:
- Downloads MIT-BIH DS1 and DS2 header (.hea) and annotation (.atr) files via wfdb into data/eval/
  (git-ignored).
- Beat codes: N L R B A a J S V r F e j n E / f Q ? (all other marks ignored).
- Uses annotated beat positions (does NOT test beat detection and is NOT a diagnosis).
- Tunes threshold T in [0.75, 0.95] step 0.01 by best F1 on DS1 only, then runs DS2 once.
- Saves results (totals + per-record) to outputs/eval.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
EVAL_DIR = PROJECT_ROOT / "data" / "eval"
OUTPUT_PATH = PROJECT_ROOT / "outputs" / "eval.json"

DS1 = [
    "101", "106", "108", "109", "112", "114", "115", "116", "118", "119", "122",
    "124", "201", "203", "205", "207", "208", "209", "215", "220", "223", "230",
]
DS2 = [
    "100", "103", "105", "111", "113", "117", "121", "123", "200", "202", "210",
    "212", "213", "214", "219", "221", "222", "228", "231", "232", "233", "234",
]
EXCLUDED_PACED = ["102", "104", "107", "217"]

BEAT_CODES = {
    "N", "L", "R", "B", "A", "a", "J", "S", "V", "r", "F", "e", "j", "n", "E", "/", "f", "Q", "?"
}
POSITIVE_CODES = {"A", "a", "J", "S", "V", "r"}
IGNORED_SCORING_CODES = {"F", "Q", "f", "/"}


def ensure_records(records: list[str]) -> None:
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    missing_files: list[str] = []
    for rec in records:
        for ext in ("hea", "atr"):
            if not (EVAL_DIR / f"{rec}.{ext}").exists():
                missing_files.append(f"{rec}.{ext}")
    if not missing_files:
        return
    try:
        print(f"Downloading {len(missing_files)} MIT-BIH files into {EVAL_DIR} via wfdb...")
        wfdb.dl_files("mitdb", dl_dir=str(EVAL_DIR), files=missing_files)
    except ImportError:
        # wfdb 7.x moved PhysioNet downloads to optional extra wfdb[cloud]; fall back to direct HTTPS.
        import requests

        print(f"wfdb[cloud] not installed; fetching {len(missing_files)} files from PhysioNet HTTPS...")
        base_url = "https://physionet.org/files/mitdb/1.0.0"
        for filename in missing_files:
            dest = EVAL_DIR / filename
            resp = requests.get(f"{base_url}/{filename}", timeout=30)
            resp.raise_for_status()
            dest.write_bytes(resp.content)


def load_beat_sequence(record_name: str) -> tuple[np.ndarray, list[str], float]:
    base = EVAL_DIR / record_name
    header = wfdb.rdheader(str(base))
    ann = wfdb.rdann(str(base), "atr")
    fs = float(header.fs)
    samples: list[int] = []
    symbols: list[str] = []
    for sample, sym in zip(ann.sample, ann.symbol):
        if sym in BEAT_CODES:
            samples.append(int(sample))
            symbols.append(str(sym))
    return np.asarray(samples, dtype=np.int64), symbols, fs


def score_counts(tp: int, fp: int, fn: int, tn: int) -> dict[str, Any]:
    sens = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    ppv = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    f1 = (2.0 * tp) / (2.0 * tp + fp + fn) if (2 * tp + fp + fn) > 0 else 0.0
    return {
        "tp": int(tp),
        "fp": int(fp),
        "fn": int(fn),
        "tn": int(tn),
        "sensitivity": round(sens, 4),
        "specificity": round(spec, 4),
        "ppv": round(ppv, 4),
        "f1": round(f1, 4),
    }


def evaluate_record(
    samples: np.ndarray,
    symbols: list[str],
    fs: float,
    threshold: float,
) -> tuple[int, int, int, int]:
    """Flag a beat as premature when its preceding RR < T * median(previous 10 RR intervals)."""
    if len(samples) < 12:
        return 0, 0, 0, 0
    rr = np.diff(samples) / fs
    tp = fp = fn = tn = 0
    # Beat i has preceding RR = rr[i - 1]; previous 10 RR intervals are rr[i - 11 : i - 1].
    for i in range(11, len(samples)):
        sym = symbols[i]
        if sym in IGNORED_SCORING_CODES:
            continue
        prev_10 = rr[i - 11 : i - 1]
        pred_pos = bool(rr[i - 1] < threshold * float(np.median(prev_10)))
        true_pos = sym in POSITIVE_CODES
        if true_pos and pred_pos:
            tp += 1
        elif (not true_pos) and pred_pos:
            fp += 1
        elif true_pos and (not pred_pos):
            fn += 1
        else:
            tn += 1
    return tp, fp, fn, tn


def evaluate_split(
    loaded: dict[str, tuple[np.ndarray, list[str], float]],
    record_ids: list[str],
    threshold: float,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    tot_tp = tot_fp = tot_fn = tot_tn = 0
    per_record: dict[str, dict[str, Any]] = {}
    for rec in record_ids:
        samples, symbols, fs = loaded[rec]
        tp, fp, fn, tn = evaluate_record(samples, symbols, fs, threshold)
        tot_tp += tp
        tot_fp += fp
        tot_fn += fn
        tot_tn += tn
        per_record[rec] = score_counts(tp, fp, fn, tn)
    return score_counts(tot_tp, tot_fp, tot_fn, tot_tn), per_record


def main() -> int:
    all_records = DS1 + DS2
    ensure_records(all_records)
    loaded = {rec: load_beat_sequence(rec) for rec in all_records}

    thresholds = [round(0.75 + 0.01 * step, 2) for step in range(21)]
    ds1_curve: list[dict[str, Any]] = []
    best_t = thresholds[0]
    best_f1 = -1.0
    best_ds1_totals: dict[str, Any] = {}
    best_ds1_per_record: dict[str, dict[str, Any]] = {}

    for t in thresholds:
        totals, per_rec = evaluate_split(loaded, DS1, t)
        ds1_curve.append({"threshold": t, **totals})
        if totals["f1"] > best_f1:
            best_f1 = totals["f1"]
            best_t = t
            best_ds1_totals = totals
            best_ds1_per_record = per_rec

    # Run DS2 ONCE at the DS1-selected threshold.
    ds2_totals, ds2_per_record = evaluate_split(loaded, DS2, best_t)

    result = {
        "method": "RR timing rule: RR[i] < T * median(previous 10 RR intervals)",
        "note": (
            "Tests a timing rule on annotated beat positions. "
            "It does not test beat detection and is not a diagnosis."
        ),
        "dataset": "MIT-BIH Arrhythmia Database v1.0.0",
        "positive_codes": sorted(POSITIVE_CODES),
        "excluded_from_scoring_codes": sorted(IGNORED_SCORING_CODES),
        "excluded_paced_records": EXCLUDED_PACED,
        "ds1_records": DS1,
        "ds2_records": DS2,
        "chosen_threshold_T": best_t,
        "ds1_totals": best_ds1_totals,
        "ds1_per_record": best_ds1_per_record,
        "ds1_tuning_curve": ds1_curve,
        "ds2_totals": ds2_totals,
        "ds2_per_record": ds2_per_record,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(f"DS1 best threshold T = {best_t:.2f} (F1 = {best_ds1_totals['f1']:.4f})")
    print("DS1 totals:", json.dumps(best_ds1_totals))
    print("DS2 totals:", json.dumps(ds2_totals))
    print(f"Saved: {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
