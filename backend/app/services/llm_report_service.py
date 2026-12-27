"""Optional constrained LLM wording service producing a placeholder-only English summary.

Waveforms never enter the prompt, and Kannada ALWAYS comes from the fixed deterministic templates.
The LLM must output one short English summary using ONLY approved placeholders and zero digits.
If check_draft() reports any problem or the LLM is disabled/unavailable, ai_summary is None and
only the normal deterministic English + Kannada reports are shown.
"""

from __future__ import annotations

import time
from typing import Any

import requests

from .. import config
from .draft_checker import check_draft, fill
from .report_generator import generate_bilingual_deterministic_report
from .report_validator import validate_bilingual_report

SYSTEM_PROMPT = (
    "Write one short plain-English ECG summary sentence or two using ONLY these placeholders "
    "with NO digits, NO number words, NO JSON, NO markdown, and NO Kannada:\n"
    "- {avg_hr} (must appear with 'average' or 'mean' and 'beats per minute' or 'bpm')\n"
    "- {min_hr} (must appear with 'lowest' or 'minimum' and 'beats per minute' or 'bpm')\n"
    "- {max_hr} (must appear with 'highest' or 'maximum' and 'beats per minute' or 'bpm')\n"
    "- {total_beats} (must appear with 'total', 'analysed', or 'analyzed')\n"
    "- {duration_min} (must appear with 'duration', 'lasted', or 'lasts' and 'minutes')\n"
    "- {sv_count} (must appear with 'supraventricular' and 'possible', 'flagged', or 'annotated')\n"
    "- {v_count} (must appear with 'ventricular' and 'possible', 'flagged', or 'annotated')\n"
    "- {longest_rr_s} (must appear with 'longest' and 'seconds')\n"
    "Put at most ONE placeholder per sentence. Always include {avg_hr}. "
    "Example: The average heart rate was {avg_hr} beats per minute."
)

USER_PROMPT = (
    "Draft a concise English summary using only allowed placeholders. "
    "Do not diagnose, recommend treatment, or use digits or number words."
)


def build_placeholder_values(data: dict[str, Any]) -> dict[str, Any]:
    """Derive exact placeholder values strictly from the verified structured JSON."""
    sym_counts = data.get("annotated_symbol_counts") or {}
    sv_count = sum(int(sym_counts.get(code, 0)) for code in ("A", "a", "J", "S"))
    v_count = sum(int(sym_counts.get(code, 0)) for code in ("V", "r"))
    return {
        "avg_hr": data.get("average_heart_rate_bpm"),
        "min_hr": data.get("minimum_heart_rate_bpm"),
        "max_hr": data.get("maximum_heart_rate_bpm"),
        "total_beats": data.get("number_of_beats"),
        "duration_min": data.get("duration_minutes"),
        "sv_count": sv_count,
        "v_count": v_count,
        "longest_rr_s": data.get("longest_rr_seconds"),
    }


def _call_llm_provider() -> tuple[str, str]:
    provider = config.LLM_PROVIDER
    if provider == "ollama":
        resp = requests.post(
            f"{config.OLLAMA_BASE_URL}/api/generate",
            json={
                "model": config.OLLAMA_MODEL,
                "system": SYSTEM_PROMPT,
                "prompt": USER_PROMPT,
                "stream": False,
            },
            timeout=config.LLM_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        body = resp.json()
        return str(body.get("response", "")).strip(), f"ollama:{config.OLLAMA_MODEL}"

    if provider == "openai":
        if not config.LLM_API_KEY:
            raise RuntimeError("LLM_API_KEY is not configured.")
        resp = requests.post(
            f"{config.LLM_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {config.LLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": config.LLM_MODEL,
                "temperature": 0.1,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": USER_PROMPT},
                ],
            },
            timeout=config.LLM_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        return str(content).strip(), f"openai:{config.LLM_MODEL}"

    raise RuntimeError(f"Unsupported LLM_PROVIDER '{provider}'.")


def get_llm_config_status() -> dict[str, Any]:
    return {
        "llm_enabled": config.LLM_ENABLED,
        "provider": config.LLM_PROVIDER,
        "model": config.OLLAMA_MODEL if config.LLM_PROVIDER == "ollama" else config.LLM_MODEL,
        "configured": bool(
            config.LLM_ENABLED
            and (config.LLM_PROVIDER == "ollama" or bool(config.LLM_API_KEY))
        ),
        "deterministic_fallback": True,
        "mode": "english_placeholder_summary_only",
        "kannada_source": "fixed_deterministic_templates",
    }


def generate_report_with_optional_llm(
    data: dict[str, Any],
    use_llm: bool = False,
    review_status: str = "pending_review",
    max_retries: int = 2,
) -> dict[str, Any]:
    """Always build deterministic EN+KN reports; optionally attach a draft_checker-verified EN summary."""
    deterministic = generate_bilingual_deterministic_report(data, review_status=review_status)
    det_validation = validate_bilingual_report(
        data, deterministic["english_text"], deterministic["kannada_text"]
    )

    if not use_llm:
        return {
            **deterministic,
            "ai_summary": None,
            "validation": det_validation,
            "llm_status": "not_requested",
            "llm_provider_info": None,
            "llm_latency_ms": None,
        }

    if not config.LLM_ENABLED:
        return {
            **deterministic,
            "ai_summary": None,
            "validation": det_validation,
            "llm_status": "disabled_fallback_deterministic",
            "llm_provider_info": f"LLM disabled (LLM_ENABLED=false; configured provider={config.LLM_PROVIDER})",
            "llm_latency_ms": 0,
        }

    values = build_placeholder_values(data)
    last_error = ""
    provider_label = f"{config.LLM_PROVIDER}"
    start_ts = time.perf_counter()

    for attempt in range(1, max_retries + 1):
        try:
            raw_text, provider_label = _call_llm_provider()
            problems = check_draft(raw_text)
            if problems:
                last_error = f"Attempt {attempt} rejected by draft_checker: {', '.join(problems)}"
                continue
            try:
                filled = fill(raw_text, values)
            except (KeyError, ValueError) as exc:
                last_error = f"Attempt {attempt} fill failed: {exc}"
                continue
            return {
                **deterministic,
                "ai_summary": filled,
                "generator_mode": "llm_summary_verified",
                "report_version": config.LLM_WRAPPER_VERSION,
                "validation": det_validation,
                "llm_status": f"accepted_attempt_{attempt}",
                "llm_provider_info": provider_label,
                "llm_latency_ms": int(round((time.perf_counter() - start_ts) * 1000)),
            }
        except Exception as exc:
            last_error = f"Attempt {attempt} failed: {exc}"
            break

    return {
        **deterministic,
        "ai_summary": None,
        "validation": det_validation,
        "llm_status": f"rejected_fallback_deterministic: {last_error}",
        "llm_provider_info": provider_label,
        "llm_latency_ms": int(round((time.perf_counter() - start_ts) * 1000)),
    }
