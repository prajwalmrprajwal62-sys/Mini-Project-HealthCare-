"""Print-ready HTML and Chromium/Edge-shaped PDF export with reliable Kannada rendering."""

from __future__ import annotations

import base64
import html
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ..config import (
    APP_NAME,
    APP_SUBTITLE,
    PDF_BROWSER_PATH,
    REPORTS_OUTPUT_DIR,
    SAFETY_STATEMENT_EN,
    STRIPS_DIR,
)


def _find_browser_executable() -> str | None:
    if PDF_BROWSER_PATH and Path(PDF_BROWSER_PATH).exists():
        return PDF_BROWSER_PATH
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    for cmd in ("msedge", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(cmd)
        if found:
            return found
    return None


def _strip_to_data_uri(strip_path: str | None) -> str | None:
    if not strip_path:
        return None
    filename = Path(strip_path).name
    file_path = STRIPS_DIR / filename
    if not file_path.exists():
        return None
    encoded = base64.b64encode(file_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def build_print_html(
    summary: dict[str, Any],
    report: dict[str, Any],
    events: list[dict[str, Any]],
) -> str:
    """Create a calm, print-ready hospital-style HTML report embedding base64 ECG strips."""
    rec_id = html.escape(str(summary.get("recording_id", "")))
    dataset = html.escape(str(summary.get("dataset", "")))
    duration_s = html.escape(str(summary.get("duration_seconds", "—")))
    fs = html.escape(str(summary.get("sampling_frequency_hz", "—")))
    lead = html.escape(str(summary.get("lead_name", "—")))
    avg_hr = html.escape(str(summary.get("average_heart_rate_bpm", "—")))
    min_hr = html.escape(str(summary.get("minimum_heart_rate_bpm", "—")))
    max_hr = html.escape(str(summary.get("maximum_heart_rate_bpm", "—")))
    beats = html.escape(str(summary.get("number_of_beats", "—")))
    sig_q = summary.get("signal_quality")
    sig_q_str = f"{sig_q}% (heuristic)" if sig_q is not None else "Not available"
    longest_rr = summary.get("longest_rr_seconds")
    longest_rr_str = f"{longest_rr} s" if longest_rr is not None else "Not available"
    status = html.escape(str(report.get("report_status", "pending_review")).replace("_", " ").title())
    gen_mode = html.escape(str(report.get("generator_mode", "deterministic")))
    report_ver = html.escape(str(report.get("report_version", "deterministic_v1")))
    ev_ver = html.escape(str(summary.get("event_source_version", "annotation_baseline_v1")))
    unreviewed_beats = html.escape(str(summary.get("unreviewed_flagged_beat_count", 0)))
    comment = html.escape(str(report.get("reviewer_comment") or "None recorded."))
    en_text = html.escape(str(report.get("english_text", "")))
    kn_text = html.escape(str(report.get("kannada_text", "")))
    validation = report.get("validation") or {}
    val_status = "PASSED" if validation.get("passed") else "REVIEW ISSUES"
    val_pct = html.escape(str(validation.get("numeric_consistency_percent", "—")))
    updated_at = html.escape(str(report.get("updated_at", "")))

    event_rows_html = []
    for ev in events[:24]:
        sym = html.escape(str(ev.get("annotation_symbol") or "—"))
        event_rows_html.append(
            f"""
            <tr>
              <td>{html.escape(str(ev.get('time_seconds')))} s</td>
              <td>{html.escape(str(ev.get('label')))}</td>
              <td>{sym}</td>
              <td>{html.escape(str(ev.get('signal_quality')))}</td>
              <td>{html.escape(str(ev.get('review_status')).replace('_', ' '))}</td>
            </tr>
            """
        )

    # Embed up to 4 clinically informative strips (prioritise beat/noise flags over start-of-record '+' markers).
    strip_events: list[dict[str, Any]] = []
    longest_ev = [e for e in events if e.get("annotation_symbol") == "RR_MAX"]
    beat_or_noise_ev = [
        e for e in events if e.get("annotation_symbol") not in ("RR_MAX", "+")
    ]
    # Include up to one PVC ('V') early if present so key morphology appears on the report.
    pvc_ev = [e for e in beat_or_noise_ev if e.get("annotation_symbol") == "V"]
    non_pvc_ev = [e for e in beat_or_noise_ev if e.get("annotation_symbol") != "V"]
    for candidate in pvc_ev[:1] + non_pvc_ev[:3]:
        if len(strip_events) < 3:
            strip_events.append(candidate)
    if longest_ev:
        strip_events.append(longest_ev[0])

    strip_blocks = []
    for ev in strip_events:
        uri = _strip_to_data_uri(ev.get("strip_path"))
        if not uri:
            continue
        strip_blocks.append(
            f"""
            <div class="strip-card">
              <div class="strip-title">{html.escape(str(ev.get('label')))} — t = {html.escape(str(ev.get('time_seconds')))} s</div>
              <img src="{uri}" alt="{html.escape(str(ev.get('label')))}" />
            </div>
            """
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{APP_NAME} — {rec_id}</title>
<style>
  @page {{ size: A4; margin: 12mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 0;
    font-family: 'Inter', 'Segoe UI', 'Nirmala UI', 'Noto Sans Kannada', Arial, sans-serif;
    color: #263238;
    background: #FFFFFF;
    font-size: 11px;
    line-height: 1.5;
  }}
  .banner {{
    background: #FFF8EB;
    border: 1px solid #E5C98E;
    color: #7A4F0B;
    padding: 7px 12px;
    font-size: 10px;
    font-weight: 600;
    margin-bottom: 14px;
    border-radius: 3px;
  }}
  .header {{
    border-bottom: 2px solid #17324D;
    padding-bottom: 10px;
    margin-bottom: 14px;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
  }}
  .brand {{
    font-size: 19px;
    font-weight: 700;
    color: #17324D;
    margin: 0;
  }}
  .subtitle {{
    font-size: 10px;
    color: #5E6B75;
    margin: 2px 0 0 0;
  }}
  .meta-right {{
    text-align: right;
    font-size: 10px;
    color: #5E6B75;
  }}
  h2 {{
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #17324D;
    border-bottom: 1px solid #D9E1E6;
    padding-bottom: 4px;
    margin: 14px 0 8px 0;
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin-bottom: 10px;
  }}
  .kpi {{
    border: 1px solid #D9E1E6;
    background: #F5F7F8;
    padding: 7px 9px;
    border-radius: 3px;
  }}
  .kpi-label {{
    font-size: 9px;
    color: #5E6B75;
    text-transform: uppercase;
    letter-spacing: 0.03em;
  }}
  .kpi-val {{
    font-size: 13px;
    font-weight: 700;
    color: #17324D;
    margin-top: 2px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 10px;
  }}
  th, td {{
    border: 1px solid #D9E1E6;
    padding: 4px 7px;
    text-align: left;
  }}
  th {{
    background: #EAF2F7;
    color: #17324D;
    font-weight: 600;
  }}
  pre.report-text {{
    white-space: pre-wrap;
    word-wrap: break-word;
    font-family: 'Inter', 'Segoe UI', 'Nirmala UI', 'Noto Sans Kannada', Arial, sans-serif;
    font-size: 8.6px;
    line-height: 1.36;
    background: #FAFBFB;
    border: 1px solid #D9E1E6;
    padding: 7px 10px;
    border-radius: 3px;
    margin: 0 0 6px 0;
  }}
  .strip-card {{
    border: 1px solid #D9E1E6;
    padding: 6px;
    margin-bottom: 8px;
    page-break-inside: avoid;
    border-radius: 3px;
  }}
  .strip-title {{
    font-size: 10px;
    font-weight: 600;
    color: #17324D;
    margin-bottom: 4px;
  }}
  .strip-card img {{
    width: 100%;
    height: auto;
    display: block;
  }}
  .note-box {{
    border: 1px solid #D9E1E6;
    background: #F5F7F8;
    padding: 8px 10px;
    font-size: 10.5px;
    border-radius: 3px;
  }}
  .footer {{
    margin-top: 14px;
    border-top: 1px solid #D9E1E6;
    padding-top: 6px;
    font-size: 9px;
    color: #5E6B75;
    display: flex;
    justify-content: space-between;
  }}
  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>
  <div class="banner">{SAFETY_STATEMENT_EN}</div>

  <div class="header">
    <div>
      <p class="brand">{APP_NAME}</p>
      <p class="subtitle">{APP_SUBTITLE}</p>
    </div>
    <div class="meta-right">
      <div><strong>Recording:</strong> {rec_id} ({dataset})</div>
      <div><strong>Status:</strong> {status} &nbsp;|&nbsp; <strong>Validator:</strong> {val_status} ({val_pct}%)</div>
      <div><strong>Updated:</strong> {updated_at}</div>
    </div>
  </div>

  <h2>1. Recording &amp; Heart-Rate Summary</h2>
  <div class="grid">
    <div class="kpi"><div class="kpi-label">Duration / Lead</div><div class="kpi-val">{duration_s} s · {lead}</div></div>
    <div class="kpi"><div class="kpi-label">Sampling Rate</div><div class="kpi-val">{fs} Hz</div></div>
    <div class="kpi"><div class="kpi-label">Avg / Min* / Max* HR</div><div class="kpi-val">{avg_hr} / {min_hr} / {max_hr} bpm</div></div>
    <div class="kpi"><div class="kpi-label">Beats / Longest R–R</div><div class="kpi-val">{beats} · {longest_rr_str}</div></div>
  </div>
  <div style="font-size:9.5px; color:#5E6B75;">
    *Min/max HR reflect single beat-to-beat intervals, not sustained rates. &nbsp;|&nbsp;
    Unreviewed flagged beats: <strong>{unreviewed_beats}</strong> &nbsp;|&nbsp;
    Signal quality: {html.escape(sig_q_str)} &nbsp;|&nbsp;
    Event source: {ev_ver} (model confidence unavailable for public annotations) &nbsp;|&nbsp;
    Generator: {gen_mode} ({report_ver})
  </div>

  <h2>2. English Draft Report</h2>
  <pre class="report-text">{en_text}</pre>

  <div class="page-break"></div>
  <div class="banner">{SAFETY_STATEMENT_EN}</div>

  <h2>3. Kannada Draft Report (ಕರಡು ECG ವರದಿ)</h2>
  <pre class="report-text" lang="kn">{kn_text}</pre>

  <div class="page-break"></div>
  <div class="banner">{SAFETY_STATEMENT_EN}</div>

  <h2>4. Flagged or Annotated Events</h2>
  <table>
    <thead>
      <tr>
        <th>Time</th>
        <th>Event Type</th>
        <th>Symbol</th>
        <th>Signal Quality</th>
        <th>Review Status</th>
      </tr>
    </thead>
    <tbody>
      {"".join(event_rows_html) if event_rows_html else '<tr><td colspan="5">No events extracted.</td></tr>'}
    </tbody>
  </table>

  <h2>5. Supporting ECG Evidence Strips</h2>
  {"".join(strip_blocks) if strip_blocks else '<p style="color:#5E6B75;">No ECG strip images available.</p>'}

  <h2>6. Reviewer Comment</h2>
  <div class="note-box">{comment}</div>

  <div class="footer">
    <span>{SAFETY_STATEMENT_EN}</span>
    <span>Source: Public de-identified ECG data · Generator: {report_ver}</span>
  </div>
</body>
</html>
"""


def export_report_pdf(
    summary: dict[str, Any],
    report: dict[str, Any],
    events: list[dict[str, Any]],
) -> tuple[Path, Path]:
    """Write print-ready HTML and render shaped PDF via local Edge/Chrome headless mode."""
    rec_id = str(summary.get("recording_id", "report"))
    html_content = build_print_html(summary, report, events)
    html_path = REPORTS_OUTPUT_DIR / f"{rec_id}_report.html"
    pdf_path = REPORTS_OUTPUT_DIR / f"{rec_id}_report.pdf"
    html_path.write_text(html_content, encoding="utf-8")

    browser = _find_browser_executable()
    if browser is None:
        raise RuntimeError(
            "No local Chromium/Edge executable found for Kannada-shaped PDF rendering. "
            "Use the print-ready HTML report route and Print → Save as PDF."
        )

    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--disable-dev-shm-usage",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.resolve().as_uri(),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
    if result.returncode != 0 or not pdf_path.exists() or pdf_path.stat().st_size == 0:
        # Fallback to legacy --headless flag if --headless=new differs.
        cmd[1] = "--headless"
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        if result.returncode != 0 or not pdf_path.exists() or pdf_path.stat().st_size == 0:
            raise RuntimeError(
                f"Browser PDF export failed: {result.stderr or result.stdout or 'unknown error'}"
            )
    return html_path, pdf_path
