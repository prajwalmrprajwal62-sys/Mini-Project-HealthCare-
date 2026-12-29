"""Event extraction (public annotations + bounded peak fallback) and ECG strip rendering."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import find_peaks

from ..config import (
    EVENT_SOURCE_VERSION_ANNOTATION,
    EVENT_SOURCE_VERSION_PEAK,
    STRIPS_DIR,
)
from .preprocessing import bandpass_filter, effective_bandpass_label, window_quality_label

# Verified MIT-BIH Arrhythmia Database symbols (Moody & Mark 2001).
# Non-normal rhythm/beat symbols are framed conservatively as possible/annotated events.
VERIFIED_BEAT_SYMBOLS = {
    "N", "L", "R", "B", "A", "a", "J", "S", "V", "r", "F", "e", "j", "n", "E", "/", "f", "Q", "?"
}

SYMBOL_MAP: dict[str, tuple[str, str]] = {
    "N": ("normal_beat", "Normal beat (annotated)"),
    "V": ("possible_premature_ventricular_beat", "Possible premature ventricular beat"),
    "r": ("possible_premature_ventricular_beat", "Annotated R-on-T premature ventricular beat"),
    "A": ("possible_atrial_premature_beat", "Possible atrial premature beat"),
    "a": ("possible_atrial_premature_beat", "Annotated aberrated atrial premature beat"),
    "S": ("possible_supraventricular_beat", "Possible supraventricular premature beat"),
    "J": ("annotated_event", "Annotated junctional premature beat"),
    "F": ("fusion_beat", "Annotated fusion beat"),
    "E": ("ventricular_escape_beat", "Annotated ventricular escape beat"),
    "e": ("escape_beat", "Annotated atrial escape beat"),
    "j": ("escape_beat", "Annotated nodal (junctional) escape beat"),
    "n": ("escape_beat", "Annotated supraventricular escape beat"),
    "L": ("annotated_event", "Annotated left bundle branch block beat"),
    "R": ("annotated_event", "Annotated right bundle branch block beat"),
    "Q": ("unknown_annotation", "Unknown or unclassifiable beat"),
    "?": ("unknown_annotation", "Beat not classified during learning"),
    "/": ("annotated_event", "Annotated paced beat"),
    "f": ("annotated_event", "Annotated fusion of paced and normal beat"),
    "~": ("noisy_segment", "Signal-quality change marker"),
    "|": ("annotated_event", "Annotated isolated QRS-like artifact"),
}


def format_timestamp(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hrs = total // 3600
    mins = (total % 3600) // 60
    secs = total % 60
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def detect_peaks_fallback(signal: np.ndarray, fs: float) -> np.ndarray:
    """Bounded SciPy R-peak fallback used only when no annotation file is present."""
    filtered = bandpass_filter(signal, fs, low_hz=0.5, high_hz=35.0)
    # Use absolute energy envelope carefully so inverted QRS complexes still trigger.
    centered = filtered - np.median(filtered)
    polarity = 1.0 if abs(np.percentile(centered, 99.5)) >= abs(np.percentile(centered, 0.5)) else -1.0
    oriented = centered * polarity
    robust_scale = float(np.percentile(oriented, 99.0) - np.median(oriented))
    if robust_scale <= 1e-6:
        return np.array([], dtype=np.int64)
    min_distance = max(1, int(round(0.32 * fs)))
    prominence = max(0.32 * robust_scale, 0.15)
    peaks, _ = find_peaks(oriented, distance=min_distance, prominence=prominence)
    return peaks.astype(np.int64)


def save_ecg_strip(
    signal: np.ndarray,
    fs: float,
    center_sample: int,
    output_path: Path,
    subtitle: str,
    accent_color: str = "#B54747",
    before_s: float = 2.5,
    after_s: float = 2.5,
    span_end_sample: int | None = None,
    units: str = "mV",
    filter_label: str | None = None,
) -> str:
    """Save a crisp clinical-style ECG strip image with thin grid and true time axis."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    start_idx = max(0, center_sample - int(round(before_s * fs)))
    if span_end_sample is not None and span_end_sample > center_sample:
        end_idx = min(len(signal), span_end_sample + int(round(after_s * fs)))
    else:
        end_idx = min(len(signal), center_sample + int(round(after_s * fs)))

    if end_idx - start_idx < 10:
        end_idx = min(len(signal), start_idx + int(round(5.0 * fs)))

    seg = np.asarray(signal[start_idx:end_idx], dtype=np.float64)
    t = (np.arange(len(seg)) + start_idx) / fs

    fig, ax = plt.subplots(figsize=(8.6, 2.75), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    # Subtle clinical grid (200 ms minor / 1 s major grid lines, calm neutral tint).
    t_min, t_max = float(t[0]), float(t[-1])
    major_x = np.arange(np.floor(t_min), np.ceil(t_max) + 1.0, 1.0)
    minor_x = np.arange(np.floor(t_min * 5) / 5.0, np.ceil(t_max * 5) / 5.0 + 0.2, 0.2)
    ax.set_xticks(major_x)
    ax.set_xticks(minor_x, minor=True)
    ax.grid(which="major", color="#D9E1E6", linewidth=0.85, zorder=0)
    ax.grid(which="minor", color="#EEF2F5", linewidth=0.45, zorder=0)

    ax.plot(t, seg, color="#17324D", linewidth=1.1, zorder=3)

    event_t = center_sample / fs
    if span_end_sample is not None and span_end_sample > center_sample:
        end_t = span_end_sample / fs
        ax.axvspan(event_t, end_t, color=accent_color, alpha=0.10, zorder=1)
        ax.axvline(event_t, color=accent_color, linestyle="--", linewidth=1.0, zorder=4)
        ax.axvline(end_t, color=accent_color, linestyle="--", linewidth=1.0, zorder=4)
    else:
        ax.axvline(event_t, color=accent_color, linestyle="--", linewidth=1.1, zorder=4)
        if 0 <= center_sample - start_idx < len(seg):
            ax.scatter(
                [event_t],
                [float(seg[center_sample - start_idx])],
                color=accent_color,
                s=22,
                zorder=5,
            )

    ax.set_xlim(t_min, t_max)
    # Only numbers, units and symbols go inside the image: the same picture is shown in
    # the English and Kannada screens, and the event name is written next to it in HTML.
    ax.set_xlabel("s", fontsize=8.5, color="#5E6B75")
    ax.set_ylabel(units, fontsize=8.5, color="#5E6B75")
    ax.tick_params(axis="both", labelsize=8, colors="#5E6B75")
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#D9E1E6")

    ax.set_title(subtitle, loc="left", fontsize=9.2, fontweight="bold", color="#263238", pad=8)
    label_text = filter_label or effective_bandpass_label(fs, len(signal), low_hz=0.5, high_hz=40.0)
    ax.text(
        1.0,
        -0.27,
        label_text,
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=7.3,
        color="#5E6B75",
    )

    plt.tight_layout()
    fig.savefig(output_path, facecolor="#FFFFFF", bbox_inches="tight")
    plt.close(fig)
    return f"/outputs/strips/{output_path.name}"


def _pick_predrawn_indices(candidates: list[dict[str, Any]], max_predrawn_strips: int) -> set[int]:
    """Choose up to max_predrawn_strips diverse candidates (always including RR_MAX) for upfront rendering."""
    if len(candidates) <= max_predrawn_strips:
        return set(range(len(candidates)))

    picked: list[int] = []
    # Reserve slot for longest detected R-R interval so it is always ready.
    for i, item in enumerate(candidates):
        if item.get("annotation_symbol") == "RR_MAX":
            picked.append(i)
            break

    budget = max_predrawn_strips
    seen_by_symbol: dict[str, int] = Counter()
    picked_set = set(picked)

    # First pass: up to 4 examples per symbol for diversity.
    for i, item in enumerate(candidates):
        if i in picked_set or len(picked) >= budget:
            continue
        sym = str(item.get("annotation_symbol") or item.get("type"))
        if seen_by_symbol[sym] < 4:
            picked.append(i)
            picked_set.add(i)
            seen_by_symbol[sym] += 1

    # Second pass: evenly sample remaining slots across the recording.
    if len(picked) < budget:
        remaining = [i for i in range(len(candidates)) if i not in picked_set]
        slots = budget - len(picked)
        if remaining:
            if len(remaining) <= slots:
                picked.extend(remaining)
            else:
                steps = np.linspace(0, len(remaining) - 1, slots, dtype=int)
                picked.extend(remaining[p] for p in steps)

    return set(picked)


def render_event_strip_image(
    signal: np.ndarray,
    fs: float,
    event: dict[str, Any],
    units: str = "mV",
) -> str:
    """Render an ECG strip PNG for a single stored event dict on demand."""
    display_signal = bandpass_filter(signal, fs, low_hz=0.5, high_hz=40.0)
    filter_label = effective_bandpass_label(fs, len(signal), low_hz=0.5, high_hz=40.0)
    recording_id = event["recording_id"]
    suffix = event["id"].split("-")[-1]
    strip_path = STRIPS_DIR / f"{recording_id}_{suffix}.png"
    meta = event.get("metadata") or {}
    t_s = float(event["time_seconds"])
    subtitle = f"t = {t_s:.2f} s ({format_timestamp(t_s)})"
    if event["type"] == "long_rr_interval" and meta.get("rr_seconds") is not None:
        subtitle += f"  •  R–R = {meta['rr_seconds']:.3f} s"
    sym = event.get("annotation_symbol")
    if sym and sym != "RR_MAX":
        subtitle += f"  •  [{sym}]"
    span_end_sample = None
    if event.get("end_time_seconds") is not None and event["type"] == "long_rr_interval":
        span_end_sample = int(round(float(event["end_time_seconds"]) * fs))
    accent = "#B7791F" if event["type"] in {"noisy_segment", "unknown_annotation", "long_rr_interval"} else "#B54747"
    return save_ecg_strip(
        signal=display_signal,
        fs=fs,
        center_sample=int(event["sample"]),
        output_path=strip_path,
        subtitle=subtitle,
        accent_color=accent,
        span_end_sample=span_end_sample,
        units=units,
        filter_label=filter_label,
    )


def extract_events_and_strips(
    record: dict[str, Any],
    quality_info: dict[str, Any],
    max_flagged_events: int = 24,
) -> dict[str, Any]:
    """Store ALL flagged/annotated events; pre-draw PNG strips for up to max_flagged_events."""
    recording_id = record["recording_id"]
    signal = np.asarray(record["signal"], dtype=np.float64)
    fs = float(record["sampling_frequency_hz"])
    units = record.get("units", "mV")
    has_annotations = bool(record.get("has_annotations"))

    # Use bandpass filtered waveform only for strip clarity when signal has DC offset/drift.
    display_signal = bandpass_filter(signal, fs, low_hz=0.5, high_hz=40.0)
    strip_filter_label = effective_bandpass_label(fs, len(signal), low_hz=0.5, high_hz=40.0)

    if has_annotations:
        evidence_source = "public_annotation"
        event_source_version = EVENT_SOURCE_VERSION_ANNOTATION
        ann_samples = np.asarray(record["annotation_samples"], dtype=np.int64)
        ann_symbols = list(record["annotation_symbols"])
        ann_aux = list(record.get("annotation_aux") or [""] * len(ann_symbols))
        beat_mask = np.array([sym in VERIFIED_BEAT_SYMBOLS for sym in ann_symbols], dtype=bool)
        beat_samples = ann_samples[beat_mask]
    else:
        evidence_source = "signal_peak_detector"
        event_source_version = EVENT_SOURCE_VERSION_PEAK
        beat_samples = detect_peaks_fallback(signal, fs)
        ann_samples = np.array([], dtype=np.int64)
        ann_symbols = []
        ann_aux = []

    symbol_counts = Counter(ann_symbols)
    normal_count = int(symbol_counts.get("N", 0)) if has_annotations else int(len(beat_samples))

    # Find longest detected R-R interval (up to 5.0 s to include pauses/missed beats).
    longest_rr_seconds: float | None = None
    longest_rr_start_sample: int | None = None
    longest_rr_end_sample: int | None = None
    if len(beat_samples) >= 2:
        rr_all = np.diff(beat_samples) / fs
        plausible_mask = (rr_all >= 0.25) & (rr_all <= 5.0)
        if np.any(plausible_mask):
            valid_indices = np.flatnonzero(plausible_mask)
            best_pos = valid_indices[int(np.argmax(rr_all[valid_indices]))]
            longest_rr_seconds = round(float(rr_all[best_pos]), 3)
            longest_rr_start_sample = int(beat_samples[best_pos])
            longest_rr_end_sample = int(beat_samples[best_pos + 1])

    # Remove old strips for this recording so re-processing stays clean.
    for old_strip in STRIPS_DIR.glob(f"{recording_id}_*.png"):
        try:
            old_strip.unlink()
        except OSError:
            pass

    candidates: list[dict[str, Any]] = []
    non_normal_beat_count = 0
    noise_artifact_count = 0
    rhythm_marker_count = 0
    derived_interval_count = 0
    flagged_total = 0

    if has_annotations:
        non_normal_indices: list[int] = []
        for idx, (sample, symbol) in enumerate(zip(ann_samples, ann_symbols)):
            if symbol == "N":
                continue
            if symbol == "+":
                aux_note = ann_aux[idx].strip()
                if not aux_note:
                    continue
                # Rhythm markers are informational transitions, NOT abnormal beats.
                rhythm_marker_count += 1
                non_normal_indices.append(idx)
                continue
            if symbol in ("~", "|"):
                noise_artifact_count += 1
                non_normal_indices.append(idx)
                continue
            if symbol in VERIFIED_BEAT_SYMBOLS:
                non_normal_beat_count += 1
                non_normal_indices.append(idx)
                continue
            # Any other non-beat symbol stays tracked honestly as noise/artifact/marker.
            noise_artifact_count += 1
            non_normal_indices.append(idx)
        flagged_total = non_normal_beat_count

        for idx in non_normal_indices:
            sample = int(ann_samples[idx])
            symbol = ann_symbols[idx]
            aux_note = ann_aux[idx].strip() if idx < len(ann_aux) else ""
            if symbol in SYMBOL_MAP:
                ev_type, ev_label = SYMBOL_MAP[symbol]
            elif symbol == "+":
                ev_type = "flagged_rhythm_event"
                ev_label = "Annotated rhythm marker"
            else:
                ev_type = "annotated_event"
                ev_label = f"Annotated event ({symbol})"

            candidates.append(
                {
                    "type": ev_type,
                    "label": ev_label,
                    "annotation_symbol": symbol,
                    "sample": sample,
                    "time_seconds": round(float(sample / fs), 3),
                    "end_time_seconds": None,
                    "span_end_sample": None,
                    "accent_color": "#B7791F" if ev_type in {"noisy_segment", "unknown_annotation"} else "#B54747",
                    "metadata": {
                        "note": aux_note or f"MIT-BIH annotation symbol '{symbol}'",
                        "source_detail": "Public annotation file (.atr). Model confidence unavailable.",
                    },
                }
            )
    else:
        # Unannotated upload: flag unusually long R-R intervals relative to median.
        if len(beat_samples) >= 3:
            rr_all = np.diff(beat_samples) / fs
            valid_rr = rr_all[(rr_all >= 0.25) & (rr_all <= 3.0)]
            if len(valid_rr) >= 2:
                med_rr = float(np.median(valid_rr))
                long_thresh = max(1.25, 1.45 * med_rr)
                long_positions = np.flatnonzero((rr_all >= long_thresh) & (rr_all <= 5.0))
                flagged_total += len(long_positions)
                for pos in long_positions:
                    s0 = int(beat_samples[pos])
                    s1 = int(beat_samples[pos + 1])
                    dur = round(float((s1 - s0) / fs), 3)
                    candidates.append(
                        {
                            "type": "long_rr_interval",
                            "label": "Long RR interval",
                            "annotation_symbol": None,
                            "sample": s0,
                            "time_seconds": round(float(s0 / fs), 3),
                            "end_time_seconds": round(float(s1 / fs), 3),
                            "span_end_sample": s1,
                            "accent_color": "#B7791F",
                            "metadata": {
                                "rr_seconds": dur,
                                "note": (
                                    f"Detected interval of {dur:.3f} s exceeded threshold ({long_thresh:.2f} s). "
                                    "Inspect strip to rule out missed beats."
                                ),
                                "source_detail": "Bounded SciPy bandpass peak detector. Model confidence unavailable.",
                            },
                        }
                    )

        # Also flag noisy 2-second windows (up to 4) if present.
        win_flags = quality_info.get("window_flags") or []
        win_s = float(quality_info.get("window_seconds") or 2.0)
        noisy_indices = [i for i, ok in enumerate(win_flags) if not ok]
        noise_artifact_count += len(noisy_indices)
        for wi in noisy_indices:
            s0 = int(round((wi * win_s + win_s / 2.0) * fs))
            candidates.append(
                {
                    "type": "noisy_segment",
                    "label": "Noisy segment",
                    "annotation_symbol": None,
                    "sample": s0,
                    "time_seconds": round(float(s0 / fs), 3),
                    "end_time_seconds": round(float((wi + 1) * win_s), 3),
                    "span_end_sample": None,
                    "accent_color": "#B7791F",
                    "metadata": {
                        "note": "Flagged by heuristic signal-quality check (flatline, saturation, or amplitude spike).",
                        "source_detail": "Heuristic signal quality. Model confidence unavailable.",
                    },
                }
            )

    # Always append longest detected R-R interval so the reviewer can visually inspect for missed beats / pauses.
    # Tracked separately as a derived summary interval, NOT counted as an abnormal beat.
    if longest_rr_seconds is not None and longest_rr_start_sample is not None and longest_rr_end_sample is not None:
        derived_interval_count = 1
        candidates.append(
            {
                "type": "long_rr_interval",
                "label": "Longest detected R–R interval",
                "annotation_symbol": "RR_MAX",
                "sample": longest_rr_start_sample,
                "time_seconds": round(float(longest_rr_start_sample / fs), 3),
                "end_time_seconds": round(float(longest_rr_end_sample / fs), 3),
                "span_end_sample": longest_rr_end_sample,
                "accent_color": "#B7791F",
                "metadata": {
                    "rr_seconds": longest_rr_seconds,
                    "note": (
                        f"Longest detected R–R interval: {longest_rr_seconds:.3f} s starting at "
                        f"{longest_rr_start_sample / fs:.2f} s. Inspect strip before interpreting as a pause; "
                        "missed beats can create an apparent gap."
                    ),
                    "source_detail": (
                        "Derived from public annotation beat locations. Model confidence unavailable."
                        if has_annotations
                        else "Derived from bounded peak detector locations. Model confidence unavailable."
                    ),
                },
            }
        )

    candidates.sort(key=lambda item: (item["time_seconds"], item["type"]))
    predrawn_indices = _pick_predrawn_indices(candidates, max_flagged_events)

    events: list[dict[str, Any]] = []
    for idx, item in enumerate(candidates, start=1):
        event_id = f"{recording_id}-ev-{idx:03d}"
        strip_url: str | None = None
        if (idx - 1) in predrawn_indices:
            strip_filename = f"{recording_id}_{event_id.split('-')[-1]}.png"
            strip_path = STRIPS_DIR / strip_filename
            subtitle = f"t = {item['time_seconds']:.2f} s ({format_timestamp(item['time_seconds'])})"
            if item["type"] == "long_rr_interval" and item["metadata"].get("rr_seconds") is not None:
                subtitle += f"  •  R–R = {item['metadata']['rr_seconds']:.3f} s"
            if item["annotation_symbol"] and item["annotation_symbol"] != "RR_MAX":
                subtitle += f"  •  [{item['annotation_symbol']}]"

            strip_url = save_ecg_strip(
                signal=display_signal,
                fs=fs,
                center_sample=item["sample"],
                output_path=strip_path,
                subtitle=subtitle,
                accent_color=item["accent_color"],
                span_end_sample=item["span_end_sample"],
                units=units,
                filter_label=strip_filter_label,
            )

        events.append(
            {
                "id": event_id,
                "recording_id": recording_id,
                "type": item["type"],
                "label": item["label"],
                "annotation_symbol": item["annotation_symbol"],
                "sample": int(item["sample"]),
                "time_seconds": float(item["time_seconds"]),
                "end_time_seconds": item["end_time_seconds"],
                "confidence": None,  # Never fabricate confidence values for annotations/heuristics.
                "evidence_source": evidence_source,
                "signal_quality": window_quality_label(item["sample"], fs, quality_info),
                "strip_path": strip_url,
                "review_status": "pending",
                "reviewer_comment": "",
                "metadata": item["metadata"],
            }
        )

    return {
        "evidence_source": evidence_source,
        "event_source_version": event_source_version,
        "beat_samples": beat_samples,
        "normal_beat_count": normal_count,
        "annotated_symbol_counts": dict(symbol_counts),
        "longest_rr_seconds": longest_rr_seconds,
        "longest_rr_start_seconds": (
            round(float(longest_rr_start_sample / fs), 2)
            if longest_rr_start_sample is not None
            else None
        ),
        "flagged_event_total": int(flagged_total),
        "non_normal_beat_count": int(non_normal_beat_count),
        "noise_artifact_count": int(noise_artifact_count),
        "rhythm_marker_count": int(rhythm_marker_count),
        "derived_interval_count": int(derived_interval_count),
        "events": events,
    }
