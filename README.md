# CardioReport-Kannada

**Human-verified bilingual AI-assisted ECG reporting for long-term Holter data**

> **Research prototype only. Not a medical device. Results require qualified clinical review.**

CardioReport-Kannada is a CSBS V Semester Mini-Project (Topic 5: *LLM-Assisted Bilingual ECG Report*) built as the software reporting layer for public, de-identified ECG data. It converts a public ECG recording into waveform views, heart-rate statistics, evidence strips, verified structured JSON, deterministic English and Kannada draft reports, numeric consistency validation, human review status tracking, and a Kannada-shaped PDF record.

It is **not** a complete wearable Holter patch, **not** clinically validated, and **not** an independent diagnostic system.

---

## Architecture

```text
Public ECG input (MIT-BIH .hea/.dat/.atr or de-identified single-lead CSV)
  → WFDB / CSV loader & validation
  → 0.5–40 Hz bandpass filtering & heuristic 2 s signal-quality check
  → Verified annotations (or bounded bandpass peak fallback) + ECG strips
  → Heart-rate statistics & canonical verified JSON (SHA-256 hashed)
  → Deterministic English & Kannada draft templates
  → Optional constrained LLM wording (disabled by default; verified before acceptance)
  → Plain-Python numeric & safety validator
  → Reviewer editing, comments, approval & audit trail (SQLite)
  → Print-ready HTML & Kannada-shaped PDF export
```

- **Frontend:** React 19, Vite 6, Tailwind CSS v4, Recharts, Lucide icons (`frontend/`).
- **Backend:** Python 3.11+, FastAPI, SQLite, WFDB, NumPy, SciPy, Pandas, Matplotlib (`backend/`).
- **Visual design reference:** Adapted from the layout patterns of [Abhishek404Yadav/healthcare-dashboard](https://github.com/Abhishek404Yadav/healthcare-dashboard) (MIT) into a calm clinical research workspace (fixed sidebar, light canvas, `#17324D` navy, `#2E6F73` muted teal, thin `#D9E1E6` borders, no marketing page or flashy effects).

---

## Bundled Public Data

Four de-identified records from the **MIT-BIH Arrhythmia Database v1.0.0** (PhysioNet, ODC-By 1.0) are stored in `data/sample/` for offline demos:

- `mitdb_100` (MLII, V5 — 30 min, 360 Hz)
- `mitdb_101` (MLII, V1 — 30 min, 360 Hz)
- `mitdb_105` (MLII, V1 — 30 min, 360 Hz; includes premature ventricular beats and signal-noise segments)
- `mitdb_119` (MLII, V1 — 30 min, 360 Hz; includes frequent premature ventricular beats)

> MIT-BIH records are **~30-minute demonstration recordings**, not 24-hour Holter traces.  
> No Sri Jayadeva Institute of Cardiovascular Sciences and Research (SJICSR) or hospital patient data is included.

**Reference:** Moody GB, Mark RG. *The impact of the MIT-BIH Arrhythmia Database.* IEEE Eng Med Biol Mag. 2001;20(3):45–50. https://physionet.org/content/mitdb/1.0.0/

---

## Quick Start (Windows PowerShell)

### 1. Backend (FastAPI + SQLite)

```powershell
cd "cardioreport-kannada\backend"
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

On first startup, the backend initializes `backend/cardioreport.db`, registers the 4 bundled MIT-BIH records, and processes `mitdb_100` automatically so the dashboard opens with real verified data.

- Health check: `http://127.0.0.1:8000/api/health`
- API docs: `http://127.0.0.1:8000/docs`

### 2. Frontend (React + Vite)

In a second terminal:

```powershell
cd "cardioreport-kannada\frontend"
npm install
npm run dev
```

Open **`http://localhost:5173`**. Vite proxies `/api` and `/outputs` to `http://127.0.0.1:8000`.

### 3. Optional LLM Wording Assistance

Deterministic English and Kannada templates work fully offline with no API key. To enable optional constrained LLM wording (which passes **only** verified scalar JSON — never raw waveforms — and falls back to the deterministic template if unavailable or rejected by the numeric validator):

1. Copy `.env.example` to `.env` in `cardioreport-kannada/`.
2. Set `LLM_ENABLED=true` and configure either local Ollama (`OLLAMA_BASE_URL`, `OLLAMA_MODEL=qwen2.5:3b`) or an OpenAI-compatible endpoint (`LLM_PROVIDER=openai`, `LLM_API_KEY`, `LLM_MODEL`).

### 4. PDF Export Note (Kannada Shaping)

`/api/reports/{recording_id}/pdf` renders a print-ready HTML document containing inline base64 ECG strips using stacked fonts (`Inter`, `Segoe UI`, `Nirmala UI`, `Noto Sans Kannada`) via local headless Microsoft Edge or Google Chrome. This guarantees accurate Kannada ligature shaping and prevents missing-glyph boxes (`☐`) for embedded Latin tokens such as `PVC` or `R–R`. A browser **Print-ready HTML** route is also available at `/api/reports/{recording_id}/html`.

---

## Automated Tests

```powershell
cd "cardioreport-kannada\backend"
.\.venv\Scripts\pytest.exe -v
```

Tests verify:
- Real MIT-BIH Record `100` loading and invalid-record error handling
- Heart-rate statistics, longest detected R–R interval, and `confidence: None` for annotation-based events
- Numeric consistency validator passing deterministic drafts (`100%`) and catching altered numbers (EN & KN), missing safety notices, and forbidden diagnostic phrases
- Safe deterministic fallback when LLM wording is disabled
- Strict CSV validation (rejects non-numeric input, parses valid ECG CSV)
- Full FastAPI lifecycle (`select` → `process` → `waveform` → `events` → `review` → `save` → blocked `approve` on mismatch → `generate` → `approve` → `html` → invalid upload `400`)

---

## Live Demo Sequence (< 10 minutes)

1. Open **Overview** — `mitdb_100` is loaded with real waveform, 1-minute HR trend, summary cards, and safety banner.
2. Scrub/zoom the ECG waveform across the 30-minute trace and click an event marker.
3. Open **ECG Recordings** — show the 4 bundled public MIT-BIH records and upload validation notice (optionally load `mitdb_105` to demonstrate noisy segments and non-normal beat review).
4. Open **Event Review** — inspect a flagged ECG strip, note `"model confidence unavailable"`, add a reviewer comment, and save status.
5. Open **Reports** — switch between **English** and **ಕನ್ನಡ** tabs, show the **Numeric Consistency Check** (`100%`), embedded ECG strips, and SHA-256 source hash.
6. Optionally click **Edit report**, alter a number, and show that **Approve report** is blocked until corrected.
7. Restore deterministic draft, click **Approve report**, expand the **Audit Trail**, and click **Download PDF**.
8. Briefly show **Dataset Information** (public data only + starter bilingual glossary) and **System Information** (limitations & future work).

---

## Team

Department of Computer Science and Business Systems, Dr. Ambedkar Institute of Technology, Bengaluru:
- **Tejas Kumar M S** — Project lead and integration
- **Tejas N** — ECG and data module
- **Prajwal M R** — Dashboard, bilingual report, guardrails, PDF export, and documentation

---

## Limitations & Safety Boundaries

- Public de-identified datasets only; no SJICSR or hospital patient data.
- Not clinically validated and not a certified medical device.
- Annotation-based events never display fabricated confidence values.
- Flagged intervals (e.g., longest detected R–R interval) are not confirmed pauses and require ECG strip inspection to rule out missed beats.
- Kannada terminology uses a deterministic starter template and awaits verification by a native Kannada-speaking clinician before any clinical use.
- Future hospital data validation, wearable patch hardware, TinyML deployment, and HL7 FHIR integration require ethics approval and separate research milestones.
