"""Signal preprocessing, heuristic signal quality checks, and peak-preserving decimation."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.signal import butter, sosfiltfilt

SIGNAL_QUALITY_METHOD = (
    "Heuristic 2-second window check: non-flatline, non-saturated, finite, and free of extreme amplitude spikes. "
    "Not a clinically validated signal-quality index."
)


def effective_bandpass_label(
    fs: float,
    signal_length: int | None = None,
    low_hz: float = 0.5,
    high_hz: float = 40.0,
) -> str:
    """Return the exact true filter label applied by bandpass_filter."""
    nyquist = fs / 2.0
    if signal_length is not None and signal_length < max(32, int(fs)):
        return "Unfiltered waveform (segment too short for bandpass)"
    if nyquist <= low_hz + 1.0:
        return "Median-centred only (sampling rate too low for bandpass)"
    safe_high = min(high_hz, nyquist - 1.0)
    if safe_high <= low_hz:
        return "Median-centred only (sampling rate too low for bandpass)"
    hi_str = f"{int(safe_high)}" if abs(safe_high - round(safe_high)) < 1e-6 else f"{safe_high:.1f}"
    lo_str = f"{int(low_hz)}" if abs(low_hz - round(low_hz)) < 1e-6 else f"{low_hz:.1f}"
    return f"Filtered waveform: {lo_str}–{hi_str} Hz Butterworth bandpass"


def bandpass_filter(
    signal: np.ndarray,
    fs: float,
    low_hz: float = 0.5,
    high_hz: float = 40.0,
    order: int = 4,
) -> np.ndarray:
    """Apply zero-phase Butterworth bandpass filtering when sampling rate permits."""
    arr = np.asarray(signal, dtype=np.float64)
    nyquist = fs / 2.0
    if len(arr) < max(32, int(fs)) or nyquist <= low_hz + 1.0:
        return arr - float(np.median(arr))

    safe_high = min(high_hz, nyquist - 1.0)
    if safe_high <= low_hz:
        return arr - float(np.median(arr))

    sos = butter(order, [low_hz / nyquist, safe_high / nyquist], btype="bandpass", output="sos")
    try:
        return sosfiltfilt(sos, arr)
    except Exception:
        return arr - float(np.median(arr))


def estimate_signal_quality(signal: np.ndarray, fs: float, window_seconds: float = 2.0) -> dict[str, Any]:
    """Compute a deterministic, transparent heuristic usable-signal percentage."""
    arr = np.asarray(signal, dtype=np.float64)
    win_len = max(16, int(round(fs * window_seconds)))
    n_windows = len(arr) // win_len

    if n_windows == 0:
        return {
            "usable_percent": None,
            "usable_windows": 0,
            "total_windows": 0,
            "window_seconds": window_seconds,
            "method": SIGNAL_QUALITY_METHOD,
            "window_flags": [],
        }

    trimmed = arr[: n_windows * win_len].reshape(n_windows, win_len)
    win_ptp = np.ptp(trimmed, axis=1)
    win_std = np.std(trimmed, axis=1)
    global_min = float(np.min(arr))
    global_max = float(np.max(arr))
    global_range = global_max - global_min

    median_ptp = float(np.median(win_ptp)) if len(win_ptp) else 0.0
    if median_ptp <= 1e-9 or global_range <= 1e-9:
        return {
            "usable_percent": 0.0,
            "usable_windows": 0,
            "total_windows": int(n_windows),
            "window_seconds": window_seconds,
            "method": SIGNAL_QUALITY_METHOD,
            "window_flags": [False] * int(n_windows),
        }

    flatline_threshold = max(1e-4, 0.03 * median_ptp)
    spike_threshold = max(5.5 * median_ptp, 6.0)
    sat_tol = 1e-6 * max(1.0, global_range)

    flags: list[bool] = []
    for i in range(n_windows):
        seg = trimmed[i]
        finite_ok = bool(np.all(np.isfinite(seg)))
        not_flat = bool(win_std[i] > flatline_threshold)
        not_spike = bool(win_ptp[i] <= spike_threshold)
        at_min = float(np.mean(np.abs(seg - global_min) <= sat_tol))
        at_max = float(np.mean(np.abs(seg - global_max) <= sat_tol))
        not_saturated = (at_min < 0.15) and (at_max < 0.15)
        flags.append(finite_ok and not_flat and not_spike and not_saturated)

    usable = sum(1 for f in flags if f)
    percent = round(100.0 * usable / n_windows, 1)
    return {
        "usable_percent": percent,
        "usable_windows": int(usable),
        "total_windows": int(n_windows),
        "window_seconds": window_seconds,
        "method": SIGNAL_QUALITY_METHOD,
        "window_flags": flags,
    }


def window_quality_label(sample: int, fs: float, quality_info: dict[str, Any]) -> str:
    """Return 'good', 'review_noise', or 'not_calculated' for a given sample location."""
    flags = quality_info.get("window_flags") or []
    win_seconds = float(quality_info.get("window_seconds") or 2.0)
    if not flags:
        return "not_calculated"
    win_idx = int((sample / fs) // win_seconds)
    win_idx = max(0, min(len(flags) - 1, win_idx))
    return "good" if flags[win_idx] else "review_noise"


def slice_waveform_envelope(
    signal: np.ndarray,
    fs: float,
    start_s: float = 0.0,
    end_s: float = 15.0,
    max_points: int = 1600,
) -> list[dict[str, float]]:
    """Slice ECG waveform with min-max envelope decimation so QRS peaks are preserved."""
    total_s = len(signal) / fs
    start_s = max(0.0, min(float(start_s), max(0.0, total_s - 0.5)))
    end_s = max(start_s + 0.5, min(float(end_s), total_s))
    i_start = int(round(start_s * fs))
    i_end = min(len(signal), int(round(end_s * fs)))
    seg = np.asarray(signal[i_start:i_end], dtype=np.float64)
    if len(seg) == 0:
        return []

    if len(seg) <= max_points:
        return [
            {
                "t": round((i_start + i) / fs, 4),
                "v": round(float(val), 4),
            }
            for i, val in enumerate(seg)
        ]

    # Pair min & max per bucket to preserve sharp R-peaks.
    buckets = max(1, max_points // 2)
    edges = np.linspace(0, len(seg), buckets + 1, dtype=int)
    points: list[dict[str, float]] = []
    for b in range(buckets):
        lo, hi = edges[b], edges[b + 1]
        if hi <= lo:
            continue
        chunk = seg[lo:hi]
        idx_min = lo + int(np.argmin(chunk))
        idx_max = lo + int(np.argmax(chunk))
        first, second = (idx_min, idx_max) if idx_min <= idx_max else (idx_max, idx_min)
        points.append({"t": round((i_start + first) / fs, 4), "v": round(float(seg[first]), 4)})
        if second != first:
            points.append({"t": round((i_start + second) / fs, 4), "v": round(float(seg[second]), 4)})
    return points
