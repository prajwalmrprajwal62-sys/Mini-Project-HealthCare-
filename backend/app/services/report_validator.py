"""Plain-Python numeric consistency and clinical safety validator for draft reports."""

from __future__ import annotations

import re
from typing import Any

# Tokens inside identifiers/timestamps/versions/ISO dates that are metadata rather than clinical quantities.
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


def _collect_allowed_numbers(data: dict[str, Any]) -> set[float]:
    """Build the exact whitelist of numeric values permitted from the verified JSON."""
    allowed: set[float] = set()

    def _add(val: Any) -> None:
        if val is None or isinstance(val, bool):
            return
        if isinstance(val, (int, float)):
            allowed.add(float(val))
            # Allow clean trailing-zero string equivalents (e.g., 30.0 vs 30).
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
        "rr_interval_count",
        "longest_rr_seconds",
        "longest_rr_start_seconds",
        "signal_quality",
        "flagged_event_total",
        "events_extracted_count",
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

    # Allow numeric record name tokens (e.g., "100" when recording_id is "mitdb_100").
    rec_name = str(data.get("record_name", ""))
    for match in _NUMBER_RE.findall(rec_name):
        _add(float(match.replace(",", "")))

    return allowed


def _extract_body_numbers(text: str, data: dict[str, Any]) -> list[float]:
    """Extract clinical/quantitative numbers while ignoring ISO timestamps, IDs, and version tags."""
    cleaned = _ISO_TS_RE.sub(" ", text)
    cleaned = _VERSION_RE.sub(" ", cleaned)
    cleaned = _EVENT_ID_RE.sub(" ", cleaned)
    cleaned = _REC_ID_RE.sub(" ", cleaned)

    # Also ignore the exact literal recording_id / dataset version strings (e.g., v1.0.0 already stripped).
    rec_id = str(data.get("recording_id", ""))
    if rec_id:
        cleaned = cleaned.replace(rec_id, " ")

    # Ignore plain markdown numbered-heading prefixes at line start like "1. Recording information"
    lines: list[str] = []
    for line in cleaned.splitlines():
        lines.append(re.sub(r"^\s*\d{1,2}\.\s+", "", line))
    cleaned = "\n".join(lines)

    nums: list[float] = []
    for raw in _NUMBER_RE.findall(cleaned):
        try:
            nums.append(float(raw.replace(",", "")))
        except ValueError:
            continue
    return nums


def _matches_allowed(value: float, allowed: set[float]) -> bool:
    for ref in allowed:
        if abs(value - ref) <= _ROUND_TOL:
            return True
    return False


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

    lower_text = text.lower()
    forbidden_found = [
        phrase for phrase in FORBIDDEN_DIAGNOSTIC_PHRASES if phrase in lower_text
    ]

    if language == "en":
        safety_present = all(marker in lower_text for marker in REQUIRED_EN_SAFETY_MARKERS)
    else:
        safety_present = all(marker in text for marker in REQUIRED_KN_SAFETY_MARKERS)

    # Verify core mandatory metrics appear in text if present in verified JSON.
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
        "missing_core_metrics": missing_core,
        "safety_statement_present": safety_present,
        "forbidden_phrases_found": forbidden_found,
        "passed": (
            len(mismatched) == 0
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
    """Validate both English and Kannada report drafts strictly against verified source JSON."""
    allowed = _collect_allowed_numbers(data)
    en_res = _validate_single_language(english_text, allowed, data, "en")
    kn_res = _validate_single_language(kannada_text, allowed, data, "kn")

    total_checked = en_res["numbers_checked"] + kn_res["numbers_checked"]
    total_matched = en_res["numbers_matched"] + kn_res["numbers_matched"]
    consistency_pct = (
        round(100.0 * total_matched / total_checked, 1) if total_checked > 0 else 100.0
    )

    issues: list[str] = []
    if en_res["mismatched_numbers"]:
        issues.append(f"English report has unverified number(s): {en_res['mismatched_numbers']}")
    if kn_res["mismatched_numbers"]:
        issues.append(f"Kannada report has unverified number(s): {kn_res['mismatched_numbers']}")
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
        "allowed_values_count": len(allowed),
        "english": en_res,
        "kannada": kn_res,
        "issues": issues,
        "source_json_hash": data.get("source_json_hash"),
    }
