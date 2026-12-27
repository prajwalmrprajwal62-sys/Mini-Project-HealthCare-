"""Configuration and path definitions for CardioReport-Kannada."""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "CardioReport-Kannada"
APP_SUBTITLE = "Human-verified bilingual ECG reporting for long-term Holter data"
APP_VERSION = "0.1.0-research"
APP_VERSION_LABEL = "v0.1 research prototype"
EVENT_SOURCE_VERSION_ANNOTATION = "annotation_baseline_v1"
EVENT_SOURCE_VERSION_PEAK = "bandpass_peak_detector_v0"
REPORT_GENERATOR_VERSION = "deterministic_v1"
LLM_WRAPPER_VERSION = "constrained_llm_v1"

SAFETY_STATEMENT_EN = (
    "Research prototype only. Not a medical device. Results require qualified clinical review."
)
REPORT_SAFETY_NOTICE_EN = (
    "This is an automatically generated research draft based on analysed ECG data. "
    "It requires review and approval by a qualified cardiologist. It is not a final diagnosis."
)
REPORT_SAFETY_NOTICE_KN = (
    "ಈ ವರದಿಯನ್ನು ಅರ್ಹ ಹೃದ್ರೋಗ ತಜ್ಞರು ಪರಿಶೀಲಿಸಬೇಕು. "
    "ಇದು ಸಂಶೋಧನಾ ಮಾದರಿ ಮಾತ್ರ; ಅಂತಿಮ ರೋಗನಿರ್ಣಯವಲ್ಲ."
)

# Resolve directories relative to cardioreport-kannada/
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
SAMPLE_DATA_DIR = DATA_DIR / "sample"
UPLOADS_DIR = DATA_DIR / "uploads"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
PLOTS_DIR = OUTPUTS_DIR / "plots"
STRIPS_DIR = OUTPUTS_DIR / "strips"
JSON_OUTPUT_DIR = OUTPUTS_DIR / "json"
REPORTS_OUTPUT_DIR = OUTPUTS_DIR / "reports"
DB_PATH = BACKEND_DIR / "cardioreport.db"

for _directory in (
    SAMPLE_DATA_DIR,
    UPLOADS_DIR,
    PLOTS_DIR,
    STRIPS_DIR,
    JSON_OUTPUT_DIR,
    REPORTS_OUTPUT_DIR,
):
    _directory.mkdir(parents=True, exist_ok=True)


def _load_dotenv_if_present() -> None:
    """Lightweight .env loader without requiring python-dotenv."""
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv_if_present()

API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

LLM_ENABLED = os.getenv("LLM_ENABLED", "false").strip().lower() in {"1", "true", "yes"}
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()
LLM_TIMEOUT_SECONDS = int(os.getenv("LLM_TIMEOUT_SECONDS", "25"))
ALLOW_UPLOAD = os.getenv("ALLOW_UPLOAD", "true").strip().lower() in {"1", "true", "yes"}
PDF_BROWSER_PATH = os.getenv("PDF_BROWSER_PATH", "").strip()

SAMPLE_CATALOG = [
    {
        "recording_id": "mitdb_100",
        "record_name": "100",
        "dataset": "MIT-BIH Arrhythmia Database",
        "dataset_short": "MIT-BIH",
        "description": "30-minute two-channel public demonstration record (MLII, V5).",
        "source_url": "https://physionet.org/content/mitdb/1.0.0/",
        "is_long_term_holter": False,
    },
    {
        "recording_id": "mitdb_101",
        "record_name": "101",
        "dataset": "MIT-BIH Arrhythmia Database",
        "dataset_short": "MIT-BIH",
        "description": "30-minute two-channel public demonstration record (MLII, V1).",
        "source_url": "https://physionet.org/content/mitdb/1.0.0/",
        "is_long_term_holter": False,
    },
    {
        "recording_id": "mitdb_105",
        "record_name": "105",
        "dataset": "MIT-BIH Arrhythmia Database",
        "dataset_short": "MIT-BIH",
        "description": "30-minute record with premature ventricular beats and signal-noise segments (MLII, V1).",
        "source_url": "https://physionet.org/content/mitdb/1.0.0/",
        "is_long_term_holter": False,
    },
    {
        "recording_id": "mitdb_119",
        "record_name": "119",
        "dataset": "MIT-BIH Arrhythmia Database",
        "dataset_short": "MIT-BIH",
        "description": "30-minute record with frequent premature ventricular beats (MLII, V1).",
        "source_url": "https://physionet.org/content/mitdb/1.0.0/",
        "is_long_term_holter": False,
    },
]
