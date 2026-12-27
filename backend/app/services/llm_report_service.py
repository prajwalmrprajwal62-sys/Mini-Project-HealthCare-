"""Optional constrained LLM wording service with strict validation and safe deterministic fallback.

Waveforms never enter the prompt — only verified structured JSON fields.
If no LLM is enabled/reachable or validation fails, the deterministic bilingual report is returned.
"""

from __future__ import annotations

import json
import time
from typing import Any

import requests

from .. import config
from .report_generator import generate_bilingual_deterministic_report
from .report_validator import validate_bilingual_report

SYSTEM_PROMPT = (
    "Write a draft ECG report from the supplied verified JSON. "
    "Use only the supplied values. Do not add events. Do not change numbers or units. "
    "Do not provide a diagnosis or treatment recommendation. "
    "Use the terms possible, flagged, and requires cardiologist review when appropriate. "
    "Include the exact research-prototype safety statement in both English and Kannada. "
    'Respond strictly as JSON with keys "english_text" and "kannada_text".'
)


def _compact_facts_for_prompt(data: dict[str, Any]) -> dict[str, Any]:
    """Strip any raw series/paths so only minimal verified scalar facts enter the prompt."""
    return {
        "recording_id": data.get("recording_id"),
        "dataset": data.get("dataset"),
        "lead_name": data.get("lead_name"),
        "duration_seconds": data.get("duration_seconds"),
        "duration_minutes": data.get("duration_minutes"),
        "sampling_frequency_hz": data.get("sampling_frequency_hz"),
        "average_heart_rate_bpm": data.get("average_heart_rate_bpm"),
        "minimum_heart_rate_bpm": data.get("minimum_heart_rate_bpm"),
        "maximum_heart_rate_bpm": data.get("maximum_heart_rate_bpm"),
        "minute_hr_min_bpm": data.get("minute_hr_min_bpm"),
        "minute_hr_max_bpm": data.get("minute_hr_max_bpm"),
        "number_of_beats": data.get("number_of_beats"),
        "longest_rr_seconds": data.get("longest_rr_seconds"),
        "longest_rr_start_seconds": data.get("longest_rr_start_seconds"),
        "signal_quality": data.get("signal_quality"),
        "flagged_event_total": data.get("flagged_event_total"),
        "evidence_source": data.get("evidence_source"),
        "event_source_version": data.get("event_source_version"),
        "events": [
            {
                "label": ev.get("label"),
                "annotation_symbol": ev.get("annotation_symbol"),
                "time_seconds": ev.get("time_seconds"),
                "review_status": ev.get("review_status"),
            }
            for ev in (data.get("events") or [])
        ],
        "required_safety_en": config.REPORT_SAFETY_NOTICE_EN,
        "required_safety_kn": config.REPORT_SAFETY_NOTICE_KN,
    }


def _call_llm_provider(prompt_payload: str) -> tuple[str, str]:
    provider = config.LLM_PROVIDER
    if provider == "ollama":
        resp = requests.post(
            f"{config.OLLAMA_BASE_URL}/api/generate",
            json={
                "model": config.OLLAMA_MODEL,
                "system": SYSTEM_PROMPT,
                "prompt": prompt_payload,
                "stream": False,
                "format": "json",
            },
            timeout=config.LLM_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        body = resp.json()
        return str(body.get("response", "")), f"ollama:{config.OLLAMA_MODEL}"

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
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt_payload},
                ],
            },
            timeout=config.LLM_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        return str(content), f"openai:{config.LLM_MODEL}"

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
    }


def generate_report_with_optional_llm(
    data: dict[str, Any],
    use_llm: bool = False,
    review_status: str = "pending_review",
    max_retries: int = 2,
) -> dict[str, Any]:
    """Generate a report deterministically, optionally attempting validated LLM wording."""
    deterministic = generate_bilingual_deterministic_report(data, review_status=review_status)
    det_validation = validate_bilingual_report(
        data, deterministic["english_text"], deterministic["kannada_text"]
    )

    if not use_llm:
        return {
            **deterministic,
            "validation": det_validation,
            "llm_status": "not_requested",
            "llm_provider_info": None,
            "llm_latency_ms": None,
        }

    if not config.LLM_ENABLED:
        return {
            **deterministic,
            "validation": det_validation,
            "llm_status": "disabled_fallback_deterministic",
            "llm_provider_info": f"LLM disabled (LLM_ENABLED=false; configured provider={config.LLM_PROVIDER})",
            "llm_latency_ms": 0,
        }

    prompt_payload = json.dumps(_compact_facts_for_prompt(data), ensure_ascii=False, indent=2)
    last_error = ""
    provider_label = f"{config.LLM_PROVIDER}"
    start_ts = time.perf_counter()

    for attempt in range(1, max_retries + 1):
        try:
            raw_output, provider_label = _call_llm_provider(prompt_payload)
            parsed = json.loads(raw_output)
            en_text = str(parsed.get("english_text", "")).strip()
            kn_text = str(parsed.get("kannada_text", "")).strip()
            if not en_text or not kn_text:
                last_error = f"Attempt {attempt}: LLM returned empty english_text or kannada_text."
                continue

            llm_validation = validate_bilingual_report(data, en_text, kn_text)
            if llm_validation["passed"]:
                return {
                    "english_text": en_text,
                    "kannada_text": kn_text,
                    "generator_mode": "llm_validated",
                    "report_version": config.LLM_WRAPPER_VERSION,
                    "validation": llm_validation,
                    "llm_status": f"accepted_attempt_{attempt}",
                    "llm_provider_info": provider_label,
                    "llm_latency_ms": int(round((time.perf_counter() - start_ts) * 1000)),
                }
            last_error = f"Attempt {attempt} rejected by validator: {'; '.join(llm_validation['issues'])}"
        except Exception as exc:
            last_error = f"Attempt {attempt} failed: {exc}"
            break

    return {
        **deterministic,
        "validation": det_validation,
        "llm_status": f"rejected_fallback_deterministic: {last_error}",
        "llm_provider_info": provider_label,
        "llm_latency_ms": int(round((time.perf_counter() - start_ts) * 1000)),
    }
