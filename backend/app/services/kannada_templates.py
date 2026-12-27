"""Reviewed deterministic Kannada clinical research templates and bilingual glossary.

Note: These deterministic templates provide safe baseline Kannada phrasing for the research
prototype. Medical terminology must be reviewed by a native Kannada-speaking clinician
before any clinical use.
"""

from __future__ import annotations

from typing import Any

from ..config import REPORT_SAFETY_NOTICE_KN

# Approved starter bilingual glossary for CardioReport-Kannada (v0.1)
BILINGUAL_GLOSSARY: list[dict[str, str]] = [
    {"english": "Draft ECG report", "kannada": "ಕರಡು ECG ವರದಿ"},
    {"english": "Recording duration", "kannada": "ರೆಕಾರ್ಡಿಂಗ್ ಅವಧಿ"},
    {"english": "Sampling frequency", "kannada": "ಸ್ಯಾಂಪ್ಲಿಂಗ್ ಆವರ್ತನ"},
    {"english": "Average heart rate", "kannada": "ಸರಾಸರಿ ಹೃದಯ ಬಡಿತ"},
    {"english": "Minimum heart rate", "kannada": "ಕನಿಷ್ಠ ಹೃದಯ ಬಡಿತ"},
    {"english": "Maximum heart rate", "kannada": "ಗರಿಷ್ಠ ಹೃದಯ ಬಡಿತ"},
    {"english": "Total beats analysed", "kannada": "ವಿಶ್ಲೇಷಿಸಿದ ಒಟ್ಟು ಬಡಿತಗಳು"},
    {"english": "Events requiring review", "kannada": "ಪರಿಶೀಲನೆ ಅಗತ್ಯವಿರುವ ಘಟನೆಗಳು"},
    {"english": "Longest detected R–R interval", "kannada": "ಪತ್ತೆಯಾದ ಅತಿ ದೀರ್ಘ R–R ಅಂತರ"},
    {"english": "Possible premature ventricular beat", "kannada": "ಸಂಭಾವ್ಯ ಅಕಾಲಿಕ ವೆಂಟ್ರಿಕ್ಯುಲರ್ ಬಡಿತ"},
    {"english": "Possible atrial premature beat", "kannada": "ಸಂಭಾವ್ಯ ಏಟ್ರಿಯಲ್ ಅಕಾಲಿಕ ಬಡಿತ"},
    {"english": "Noisy segment", "kannada": "ಶಬ್ದಯುಕ್ತ ಭಾಗ"},
    {"english": "Signal quality", "kannada": "ಸಿಗ್ನಲ್ ಗುಣಮಟ್ಟ"},
    {"english": "Pending cardiologist review", "kannada": "ಹೃದ್ರೋಗ ತಜ್ಞರ ಪರಿಶೀಲನೆಗೆ ಬಾಕಿ"},
    {"english": "Research prototype, not a medical device", "kannada": "ಸಂಶೋಧನಾ ಮಾದರಿ ಮಾತ್ರ; ವೈದ್ಯಕೀಯ ಸಾಧನವಲ್ಲ"},
]

EVENT_LABEL_KN: dict[str, str] = {
    "possible_premature_ventricular_beat": "ಸಂಭಾವ್ಯ ಅಕಾಲಿಕ ವೆಂಟ್ರಿಕ್ಯುಲರ್ ಬಡಿತ",
    "possible_atrial_premature_beat": "ಸಂಭಾವ್ಯ ಏಟ್ರಿಯಲ್ ಅಕಾಲಿಕ ಬಡಿತ",
    "possible_supraventricular_beat": "ಸಂಭಾವ್ಯ ಸುಪ್ರಾವೆಂಟ್ರಿಕ್ಯುಲರ್ ಬಡಿತ",
    "fusion_beat": "ಸಂಯೋಜಿತ (ಫ್ಯೂಷನ್) ಬಡಿತ — ಟಿಪ್ಪಣಿ",
    "ventricular_escape_beat": "ವೆಂಟ್ರಿಕ್ಯುಲರ್ ಎಸ್ಕೇಪ್ ಬಡಿತ — ಟಿಪ್ಪಣಿ",
    "escape_beat": "ಎಸ್ಕೇಪ್ ಬಡಿತ — ಟಿಪ್ಪಣಿ",
    "noisy_segment": "ಸಿಗ್ನಲ್-ಗುಣಮಟ್ಟ ಬದಲಾವಣೆ ಗುರುತು",
    "long_rr_interval": "ಪತ್ತೆಯಾದ ದೀರ್ಘ R–R ಅಂತರ",
    "unknown_annotation": "ಅಜ್ಞಾತ ಅಥವಾ ವರ್ಗೀಕರಿಸಲಾಗದ ಬಡಿತ",
    "flagged_rhythm_event": "ಗುರುತಿಸಿದ ಲಯ ಟಿಪ್ಪಣಿ",
    "annotated_event": "ಟಿಪ್ಪಣಿ ಮಾಡಿದ ಘಟನೆ",
}

EVIDENCE_SOURCE_KN: dict[str, str] = {
    "public_annotation": "ಸಾರ್ವಜನಿಕ ಟಿಪ್ಪಣಿ ಕಡತ (ಮಾದರಿ ವಿಶ್ವಾಸಾರ್ಹತೆ ಲಭ್ಯವಿಲ್ಲ)",
    "signal_peak_detector": "ಸಿಗ್ನಲ್ ಶಿಖರ ಪತ್ತೆಕಾರಕ (ಮಾದರಿ ವಿಶ್ವಾಸಾರ್ಹತೆ ಲಭ್ಯವಿಲ್ಲ)",
}

REVIEW_STATUS_KN: dict[str, str] = {
    "pending_review": "ಪರಿಶೀಲನೆಗೆ ಬಾಕಿ",
    "edited_by_reviewer": "ಪರಿಶೀಲಕರು ತಿದ್ದುಪಡಿ ಮಾಡಿದ್ದಾರೆ",
    "approved": "ಅನುಮೋದಿಸಲಾಗಿದೆ",
    "requires_reprocessing": "ಮರು-ಸಂಸ್ಕರಣೆ ಅಗತ್ಯವಿದೆ",
}

NOT_AVAILABLE_KN = "ಲಭ್ಯವಿಲ್ಲ"


def _fmt(value: Any) -> str:
    if value is None:
        return NOT_AVAILABLE_KN
    return str(value)


def render_kannada_draft(data: dict[str, Any], review_status: str = "pending_review") -> str:
    """Populate the deterministic Kannada draft strictly from verified JSON fields."""
    rec_id = data.get("recording_id", NOT_AVAILABLE_KN)
    dataset = data.get("dataset", NOT_AVAILABLE_KN)
    lead = data.get("lead_name", NOT_AVAILABLE_KN)
    duration_s = _fmt(data.get("duration_seconds"))
    duration_m = _fmt(data.get("duration_minutes"))
    fs = _fmt(data.get("sampling_frequency_hz"))
    avg_hr = _fmt(data.get("average_heart_rate_bpm"))
    min_hr = _fmt(data.get("minimum_heart_rate_bpm"))
    max_hr = _fmt(data.get("maximum_heart_rate_bpm"))
    beats = _fmt(data.get("number_of_beats"))
    sig_q = data.get("signal_quality")
    sig_q_line = f"{sig_q}% (ಪ್ರಾಯೋಗಿಕ ಅಂದಾಜು)" if sig_q is not None else NOT_AVAILABLE_KN

    longest_rr = data.get("longest_rr_seconds")
    longest_start = data.get("longest_rr_start_seconds")
    if longest_rr is not None and longest_start is not None:
        longest_line = (
            f"ಪತ್ತೆಯಾದ ಅತಿ ದೀರ್ಘ R–R ಅಂತರ: {longest_rr} ಸೆಕೆಂಡುಗಳು "
            f"(ಆರಂಭ: {longest_start} ಸೆಕೆಂಡುಗಳು). "
            "ಇದನ್ನು ವಿರಾಮ (pause) ಎಂದು ನಿರ್ಧರಿಸುವ ಮೊದಲು ECG ಪಟ್ಟಿಯನ್ನು ಪರಿಶೀಲಿಸಿ; "
            "ತಪ್ಪಿದ ಬಡಿತಗಳು ಅಂತರವನ್ನು ಉದ್ದವಾಗಿ ತೋರಿಸಬಹುದು."
        )
    else:
        longest_line = f"ಪತ್ತೆಯಾದ ಅತಿ ದೀರ್ಘ R–R ಅಂತರ: {NOT_AVAILABLE_KN}."

    non_normal_beats = data.get("non_normal_beat_count", data.get("flagged_event_total", 0))
    unreviewed_beats = data.get("unreviewed_flagged_beat_count", non_normal_beats)
    noise_count = data.get("noise_artifact_count", 0)
    rhythm_markers = data.get("rhythm_marker_count", 0)
    derived_intervals = data.get("derived_interval_count", 0)
    all_events = data.get("events", [])
    priority_limit = int(data.get("report_priority_count") or 24)
    with_strips = [e for e in all_events if e.get("strip_path")]
    events = sorted(
        (with_strips[:priority_limit] if with_strips else all_events[:priority_limit]),
        key=lambda e: (e.get("time_seconds", 0), e.get("type", "")),
    )
    ev_source = EVIDENCE_SOURCE_KN.get(
        str(data.get("evidence_source", "")), NOT_AVAILABLE_KN
    )
    status_label = REVIEW_STATUS_KN.get(review_status, review_status)
    version = data.get("event_source_version", NOT_AVAILABLE_KN)
    generated_at = data.get("generated_at", NOT_AVAILABLE_KN)

    event_lines: list[str] = []
    if not events:
        event_lines.append("ಪರಿಶೀಲನೆಗೆ ಯಾವುದೇ ಘಟನೆಗಳು ಆಯ್ಕೆಯಾಗಿಲ್ಲ.")
    else:
        for ev in events:
            kn_label = EVENT_LABEL_KN.get(ev.get("type", ""), ev.get("label", "ಟಿಪ್ಪಣಿ ಘಟನೆ"))
            t_s = ev.get("time_seconds")
            sym = ev.get("annotation_symbol")
            sym_note = f" [ಚಿಹ್ನೆ: {sym}]" if sym and sym != "RR_MAX" else ""
            event_lines.append(f"- {kn_label}{sym_note} — ಸಮಯ: {t_s} ಸೆಕೆಂಡುಗಳು")

    events_block = "\n".join(event_lines)

    return f"""ಕರಡು ECG ವರದಿ

ರೆಕಾರ್ಡಿಂಗ್ ಮಾಹಿತಿ
ರೆಕಾರ್ಡಿಂಗ್ ಗುರುತು: {rec_id}
ಡೇಟಾಸೆಟ್: {dataset}
ಆಯ್ಕೆಮಾಡಿದ ಚಾನೆಲ್: {lead}
ರೆಕಾರ್ಡಿಂಗ್ ಅವಧಿ: {duration_s} ಸೆಕೆಂಡುಗಳು ({duration_m} ನಿಮಿಷಗಳು)
ಸ್ಯಾಂಪ್ಲಿಂಗ್ ಆವರ್ತನ: {fs} Hz
ವಿಶ್ಲೇಷಣಾ ಸಮಯ: {generated_at}
ಆಧಾರ ಮೂಲ: {ev_source} ({version})
ಪರಿಶೀಲನಾ ಸ್ಥಿತಿ: {status_label}

ಹೃದಯ ಬಡಿತದ ಸಾರಾಂಶ
ಸರಾಸರಿ ಹೃದಯ ಬಡಿತ: ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ {avg_hr}
ಕನಿಷ್ಠ ಬಡಿತ-ಬಡಿತ ಹೃದಯ ಬಡಿತ (ಒಂದು ಅಂತರ): ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ {min_hr}
ಗರಿಷ್ಠ ಬಡಿತ-ಬಡಿತ ಹೃದಯ ಬಡಿತ (ಒಂದು ಅಂತರ): ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ {max_hr}
ಗಮನಿಸಿ: ಕನಿಷ್ಠ ಮತ್ತು ಗರಿಷ್ಠ ಮೌಲ್ಯಗಳು ಒಂದೊಂದು ಬಡಿತ-ಬಡಿತದ ಅಂತರವನ್ನು ಮಾತ್ರ ಸೂಚಿಸುತ್ತವೆ; ಬ್ರಾಡಿಕಾರ್ಡಿಯಾ ಅಥವಾ ಟ್ಯಾಕಿಕಾರ್ಡಿಯಾ ನಿರಂತರವಾಗಿದೆಯೇ ಎಂದು ಇವುಗಳಿಂದ ಹೇಳಲಾಗುವುದಿಲ್ಲ.
ವಿಶ್ಲೇಷಿಸಿದ ಒಟ್ಟು ಬಡಿತಗಳು: {beats}
ಸಿಗ್ನಲ್ ಗುಣಮಟ್ಟ: {sig_q_line}
{longest_line}

ಗುರುತಿಸಿದ ಅಥವಾ ಟಿಪ್ಪಣಿ ಮಾಡಿದ ಘಟನೆಗಳು
ಅಸಾಮಾನ್ಯ ಅಥವಾ ವರ್ಗೀಕರಿಸಲಾಗದ ಬಡಿತಗಳು: {non_normal_beats}
ಪರಿಶೀಲಿಸದ ಗುರುತಿಸಿದ ಬಡಿತಗಳು: {unreviewed_beats}
ಸಿಗ್ನಲ್-ಗುಣಮಟ್ಟ/ಆರ್ಟಿಫ್ಯಾಕ್ಟ್ ಗುರುತುಗಳು: {noise_count}
ಲಯ ಬದಲಾವಣೆ ಗುರುತುಗಳು (ಮಾಹಿತಿಗಾಗಿ ಮಾತ್ರ; ಅಸಾಮಾನ್ಯ ಬಡಿತಗಳಲ್ಲ): {rhythm_markers}
ಲೆಕ್ಕಹಾಕಿದ ದೀರ್ಘ R–R ಸಾರಾಂಶ ಅಂತರಗಳು: {derived_intervals}
ಈ ಕರಡಿನಲ್ಲಿ ಪಟ್ಟಿ ಮಾಡಿದ ಆದ್ಯತಾ ನಮೂದುಗಳು: {len(events)}
{events_block}

ಸುರಕ್ಷತಾ ಸೂಚನೆ
{REPORT_SAFETY_NOTICE_KN}
ಗಮನಿಸಿ: ಈ ಕನ್ನಡ ವಾಕ್ಯರಚನೆಯು ನಿಗದಿತ ಸಂಶೋಧನಾ ಮಾದರಿಯಾಗಿದೆ; ವೈದ್ಯಕೀಯ ಬಳಕೆಗೆ ಮೊದಲು ಕನ್ನಡ ಬಲ್ಲ ಅರ್ಹ ಹೃದ್ರೋಗ ತಜ್ಞರ ಪರಿಶೀಲನೆ ಅಗತ್ಯವಿದೆ.
"""
