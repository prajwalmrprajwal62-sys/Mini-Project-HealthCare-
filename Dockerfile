# Multi-stage Dockerfile for deploying CardioReport-Kannada as a single Render Web Service.
# Stage 1 builds the React + Vite frontend.
# Stage 2 runs FastAPI + WFDB + SciPy + Matplotlib + Chromium (with Noto/Lohit Kannada fonts).

FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MPLBACKEND=Agg \
    PORT=10000 \
    LLM_ENABLED=false \
    ALLOW_UPLOAD=false \
    PDF_BROWSER_PATH=/usr/bin/chromium

# Install headless Chromium + fontconfig + Noto/Lohit Kannada fonts for clean PDF export.
RUN apt-get update && apt-get install -y --no-install-recommends \
      chromium \
      fontconfig \
      fonts-noto-core \
      fonts-lohit-knda \
      fonts-liberation \
    && test -x /usr/bin/chromium \
    && fc-cache -fv \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r ./backend/requirements.txt

COPY backend/app ./backend/app
COPY data ./data
COPY outputs/eval.json ./outputs/eval.json
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

RUN mkdir -p outputs/plots outputs/strips outputs/json outputs/reports data/uploads

WORKDIR /app/backend
# Pre-seed SQLite and mitdb_100 strips at build time so Render free tier boots in <1s
# without hitting startup CPU/RAM spikes or port-scan timeouts.
RUN python -c "from app.db import init_db; from app.services.pipeline import seed_sample_catalog, process_recording; init_db(); seed_sample_catalog(); process_recording('mitdb_100')"

EXPOSE 10000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
