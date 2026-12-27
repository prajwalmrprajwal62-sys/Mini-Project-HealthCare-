"""Plain-Python numeric consistency, field-binding, and clinical safety validator for draft reports."""

from __future__ import annotations

import re
from typing import Any

_ISO_TS_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})?\b")
_VERSION_RE = re.compile(r"\b(?:[a-zA-Z0-9]+_)+v\d+(?:\.\d+)?\b|\bv\d+(?:\.\d+)+\b")
_REC_ID_RE = re.compile(r"\b(?:mitdb|ltafdb|csv|wfdb)_[A-Za-z0-9_-]+\b", re.IGNORECASE)
_EVENT_ID_RE = re.compile(r"\b[A-Za-z0-9_-]+-ev-\d+\b", re.IGNORECASE)
_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])(\d+(?:,\d{3})*(?:\.\d+)?)(?![A-Za-z0-9_])")
_ROUND_TOL = 1e-6

FORBIDDEN_DIAGNOSTIC_PHRASES = (
    "confirmed diagnosis",
    "definitive diagnosis",
    "diagnoses atrial fibrillation",
    "diagnosed with atrial fibrillation",
    "start medication",
    "prescribe ",
    "replaces cardiologist",
    "no cardiologist review needed",
    "clinically validated",
    "certified medical device",
)

REQUIRED_EN_SAFETY_MARKERS = ("not a final diagnosis", "cardiologist")
REQUIRED_KN_SAFETY_MARKERS = ("ಹೃದ್ರೋಗ ತಜ್ಞರು", "ಅಂತಿಮ ರೋಗನಿರ್ಣಯವಲ್ಲ")

# Field-bound patterns tie each numeric value directly to its report label so swapped values
# (e.g., swapping minimum and maximum heart rate) are caught and blocked immediately.
EN_FIELD_PATTERNS: list[tuple[str, str]] = [
    ("duration_seconds", r"Recording duration:\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*seconds"),
    ("sampling_frequency_hz", r"Sampling frequency:\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*Hz"),
    ("average_heart_rate_bpm", r"Average heart rate:\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*bpm"),
    ("minimum_heart_rate_bpm", r"Minimum (?:beat-to-beat|instantaneous) heart rate(?:\s*\([^)]*\))?:\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*bpm"),
    ("maximum_heart_rate_bpm", r"Maximum (?:beat-to-beat|instantaneous) heart rate(?:\s*\([^)]*\))?:\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*bpm"),
    ("number_of_beats", r"Total beats analysed:\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("signal_quality", r"Signal quality:\s*(\d+(?:,\d{3})*(?:\.\d+)?)%"),
    ("longest_rr_seconds", r"Longest detected R[–-]R interval:\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*seconds"),
    ("non_normal_beat_count", r"Non-normal or unclassifiable beats:\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("unreviewed_flagged_beat_count", r"Unreviewed flagged beats:\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("noise_artifact_count", r"Signal-quality/artifact markers:\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("rhythm_marker_count", r"Rhythm change markers(?:\s*\([^)]*\))?:\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
]

KN_FIELD_PATTERNS: list[tuple[str, str]] = [
    ("duration_seconds", r"ರೆಕಾರ್ಡಿಂಗ್ ಅವಧಿ:\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*ಸೆಕೆಂಡುಗಳು"),
    ("sampling_frequency_hz", r"ಸ್ಯಾಂಪ್ಲಿಂಗ್ ಆವರ್ತನ:\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*Hz"),
    ("average_heart_rate_bpm", r"ಸರಾಸರಿ ಹೃದಯ ಬಡಿತ:\s*ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("minimum_heart_rate_bpm", r"ಕನಿಷ್ಠ(?:\s+ಬಡಿತ-ಬಡಿತ)? ಹೃದಯ ಬಡಿತ(?:\s*\([^)]*\))?:\s*ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("maximum_heart_rate_bpm", r"ಗರಿಷ್ಠ(?:\s+ಬಡಿತ-ಬಡಿತ)? ಹೃದಯ ಬಡಿತ(?:\s*\([^)]*\))?:\s*ಪ್ರತಿ ನಿಮಿಷಕ್ಕೆ\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("number_of_beats", r"ವಿಶ್ಲೇಷಿಸಿದ ಒಟ್ಟು ಬಡಿತಗಳು:\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("signal_quality", r"ಸಿಗ್ನಲ್ ಗುಣಮಟ್ಟ:\s*(\d+(?:,\d{3})*(?:\.\d+)?)%"),
    ("longest_rr_seconds", r"ಪತ್ತೆಯಾದ ಅತಿ ದೀರ್ಘ R[–-]R ಅಂತರ:\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*ಸೆಕೆಂಡುಗಳು"),
    ("non_normal_beat_count", r"ಅಸಾಮಾನ್ಯ ಅಥವಾ ವರ್ಗೀಕರಿಸಲಾಗದ ಬಡಿತಗಳು:\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("unreviewed_flagged_beat_count", r"ಪರಿಶೀಲಿಸದ ಗುರುತಿಸಿದ ಬಡಿತಗಳು:\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("noise_artifact_count", r"ಸಿಗ್ನಲ್-ಗುಣಮಟ್ಟ/ಆರ್ಟಿಫ್ಯಾಕ್ಟ್ ಗುರುತುಗಳು:\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
    ("rhythm_marker_count", r"ಲಯ ಬದಲಾವಣೆ ಗುರುತುಗಳು(?:\s*\([^)]*\))?:\s*(\d+(?:,\d{3})*(?:\.\d+)?)"),
]


def _collect_allowed_numbers(data: dict[str, Any]) -> set[float]:
    """Build the exact whitelist of numeric values permitted from the verified JSON."""
    allowed: set[float] = set()

    def _add(val: Any) -> None:
        if val is None or isinstance(val, bool):
            return
        if isinstance(val, (int, float)):
            allowed.add(float(val))
            allowed.add(round(float(val), 4))

    for key in (
        "duration_seconds",
        "duration_minutes",
        "sampling_frequency_hz",
        "channel_count",
        "average_heart_rate_bpm",
        "minimum_heart_rate_bpm",
        "maximum_heart_rate_bpm",
        "minute_hr_min_bpm",
        "minute_hr_max_bpm",
        "number_of_beats",
        "normal_beat_count",
        "non_normal_beat_count",
        "unreviewed_flagged_beat_count",
        "noise_artifact_count",
        "rhythm_marker_count",
        "derived_interval_count",
        "rr_interval_count",
        "longest_rr_seconds",
        "longest_rr_start_seconds",
        "signal_quality",
        "flagged_event_total",
        "events_extracted_count",
        "report_priority_count",
    ):
        _add(data.get(key))

    for count in (data.get("annotated_symbol_counts") or {}).values():
        _add(count)

    events = data.get("events") or []
    _add(len(events))
    for ev in events:
        _add(ev.get("time_seconds"))
        _add(ev.get("end_time_seconds"))
        _add(ev.get("sample"))
        _add(ev.get("confidence"))

    rec_name = str(data.get("record_name", ""))
    for match in _NUMBER_RE.findall(rec_name):
        _add(float(match.replace(",", "")))

    return allowed


def _extract_body_numbers(text: str, data: dict[str, Any]) -> list[float]:
    cleaned = _ISO_TS_RE.sub(" ", text)
    cleaned = _VERSION_RE.sub(" ", cleaned)
    cleaned = _EVENT_ID_RE.sub(" ", cleaned)
    cleaned = _REC_ID_RE.sub(" ", cleaned)

    rec_id = str(data.get("recording_id", ""))
    if rec_id:
        cleaned = cleaned.replace(rec_id, " ")

    lines = [re.sub(r"^\s*\d{1,2}\.\s+", "", line) for line in cleaned.splitlines()]
    cleaned = "\n".join(lines)

    nums: list[float] = []
    for raw in _NUMBER_RE.findall(cleaned):
        try:
            nums.append(float(raw.replace(",", "")))
        except ValueError:
            continue
    return nums


def _matches_allowed(value: float, allowed: set[float]) -> bool:
    return any(abs(value - ref) <= _ROUND_TOL for ref in allowed)


def _check_field_bindings(
    text: str,
    data: dict[str, Any],
    patterns: list[tuple[str, str]],
) -> tuple[int, int, list[str]]:
    checked = 0
    matched = 0
    mismatches: list[str] = []
    for field_key, pattern in patterns:
        expected = data.get(field_key)
        if expected is None or isinstance(expected, bool):
            continue
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match is None:
            continue
        checked += 1
        found_val = float(match.group(1).replace(",", ""))
        if abs(found_val - float(expected)) <= _ROUND_TOL:
            matched += 1
        else:
            mismatches.append(f"{field_key}: expected {expected}, found {found_val}")
    return checked, matched, mismatches


def _validate_single_language(
    text: str,
    allowed: set[float],
    data: dict[str, Any],
    language: str,
) -> dict[str, Any]:
    extracted = _extract_body_numbers(text, data)
    matched: list[float] = []
    mismatched: list[float] = []
    for num in extracted:
        if _matches_allowed(num, allowed):
            matched.append(num)
        else:
            mismatched.append(num)

    field_patterns = EN_FIELD_PATTERNS if language == "en" else KN_FIELD_PATTERNS
    fields_checked, fields_matched, field_mismatches = _check_field_bindings(
        text, data, field_patterns
    )

    lower_text = text.lower()
    forbidden_found = [
        phrase for phrase in FORBIDDEN_DIAGNOSTIC_PHRASES if phrase in lower_text
    ]

    if language == "en":
        safety_present = all(marker in lower_text for marker in REQUIRED_EN_SAFETY_MARKERS)
    else:
        safety_present = all(marker in text for marker in REQUIRED_KN_SAFETY_MARKERS)

    missing_core: list[str] = []
    for key, label in (
        ("average_heart_rate_bpm", "average heart rate"),
        ("number_of_beats", "beat count"),
    ):
        val = data.get(key)
        if val is not None and not any(abs(num - float(val)) <= _ROUND_TOL for num in extracted):
            missing_core.append(f"{label} ({val})")

    return {
        "language": language,
        "numbers_checked": len(extracted),
        "numbers_matched": len(matched),
        "mismatched_numbers": sorted(set(mismatched)),
        "fields_checked": fields_checked,
        "fields_matched": fields_matched,
        "field_mismatches": field_mismatches,
        "missing_core_metrics": missing_core,
        "safety_statement_present": safety_present,
        "forbidden_phrases_found": forbidden_found,
        "passed": (
            len(mismatched) == 0
            and len(field_mismatches) == 0
            and safety_present
            and len(forbidden_found) == 0
            and len(missing_core) == 0
        ),
    }


def validate_bilingual_report(
    data: dict[str, Any],
    english_text: str,
    kannada_text: str,
) -> dict[str, Any]:
    """Validate both English and Kannada drafts for whitelist numbers, field bindings, and safety."""
    allowed = _collect_allowed_numbers(data)
    en_res = _validate_single_language(english_text, allowed, data, "en")
    kn_res = _validate_single_language(kannada_text, allowed, data, "kn")

    total_checked = en_res["numbers_checked"] + kn_res["numbers_checked"]
    total_matched = en_res["numbers_matched"] + kn_res["numbers_matched"]
    total_fields_checked = en_res["fields_checked"] + kn_res["fields_checked"]
    total_fields_matched = en_res["fields_matched"] + kn_res["fields_matched"]
    consistency_pct = (
        round(100.0 * total_matched / total_checked, 1) if total_checked > 0 else 100.0
    )

    issues: list[str] = []
    if en_res["mismatched_numbers"]:
        issues.append(f"English report has unverified number(s): {en_res['mismatched_numbers']}")
    if kn_res["mismatched_numbers"]:
        issues.append(f"Kannada report has unverified number(s): {kn_res['mismatched_numbers']}")
    if en_res["field_mismatches"]:
        issues.append(f"English field mismatch: {'; '.join(en_res['field_mismatches'])}")
    if kn_res["field_mismatches"]:
        issues.append(f"Kannada field mismatch: {'; '.join(kn_res['field_mismatches'])}")
    if en_res["missing_core_metrics"]:
        issues.append(f"English report is missing core metric(s): {', '.join(en_res['missing_core_metrics'])}")
    if kn_res["missing_core_metrics"]:
        issues.append(f"Kannada report is missing core metric(s): {', '.join(kn_res['missing_core_metrics'])}")
    if not en_res["safety_statement_present"]:
        issues.append("English report is missing the required cardiologist-review safety statement.")
    if not kn_res["safety_statement_present"]:
        issues.append("Kannada report is missing the required cardiologist-review safety statement.")
    if en_res["forbidden_phrases_found"]:
        issues.append(f"English report contains disallowed phrasing: {', '.join(en_res['forbidden_phrases_found'])}")
    if kn_res["forbidden_phrases_found"]:
        issues.append(f"Kannada report contains disallowed phrasing: {', '.join(kn_res['forbidden_phrases_found'])}")

    return {
        "passed": en_res["passed"] and kn_res["passed"],
        "numeric_consistency_percent": consistency_pct,
        "total_numbers_checked": total_checked,
        "total_numbers_matched": total_matched,
        "total_fields_checked": total_fields_checked,
        "total_fields_matched": total_fields_matched,
        "allowed_values_count": len(allowed),
        "english": en_res,
        "kannada": kn_res,
        "issues": issues,
        "source_json_hash": data.get("source_json_hash"),
    }
