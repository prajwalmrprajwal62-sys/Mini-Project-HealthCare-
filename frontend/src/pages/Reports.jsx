import { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Download, ExternalLink, RefreshCw, ShieldCheck } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import { UI_STRINGS, formatSecondsToClock, tr } from '../data/i18n'
import { api } from '../services/api'

export default function Reports({
  language,
  role = 'technician',
  recordingId,
  reportData,
  loading,
  onRefresh,
  onStatusChange,
}) {
  const t = UI_STRINGS[language] || UI_STRINGS.en
  const isTechnician = role === 'technician'
  const isCardiologist = role === 'cardiologist'
  const [tab, setTab] = useState('en')
  const [editing, setEditing] = useState(false)
  const [enDraft, setEnDraft] = useState('')
  const [knDraft, setKnDraft] = useState('')
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState(null)
  const [showAudit, setShowAudit] = useState(false)

  const report = reportData?.report || null
  const summary = reportData?.summary || null
  const auditTrail = reportData?.audit_trail || []
  const llmInfo = reportData?.llm || null
  const validation = report?.validation || null
  const isApproved = report?.report_status === 'approved'
  const lockedByApproval = isTechnician && isApproved
  const handoverStatus = isApproved
    ? 'approved'
    : report?.sent_at
      ? 'waiting_cardiologist'
      : 'with_technician'

  useEffect(() => {
    if (report) {
      setEnDraft(report.english_text || '')
      setKnDraft(report.kannada_text || '')
      setComment(report.reviewer_comment || '')
      setEditing(false)
    }
  }, [report?.recording_id, report?.updated_at])

  useEffect(() => {
    if (isTechnician) setEditing(false)
    setMessage(null)
  }, [isTechnician, role])

  const runAction = async (fn, successMsg) => {
    setBusy(true)
    setMessage(null)
    try {
      await fn()
      await onRefresh()
      if (onStatusChange) await onStatusChange()
      setMessage({ type: 'ok', text: successMsg })
    } catch (err) {
      setMessage({ type: 'err', text: err.message || 'Action failed.' })
    } finally {
      setBusy(false)
    }
  }

  if (loading && !report) {
    return (
      <div className="clinical-card p-6 text-sm" style={{ color: '#5E6B75' }}>
        {tr('Loading draft report…')}
      </div>
    )
  }

  if (!report || !summary) {
    return (
      <div className="clinical-card p-6 text-sm" style={{ color: '#5E6B75' }}>
        {tr('No draft report available yet. Select and process a public ECG recording first.')}
      </div>
    )
  }

  const events = summary.events || []
  const longestEv = events.find((e) => e.annotation_symbol === 'RR_MAX')
  const flagEvents = events.filter((e) => e.annotation_symbol !== 'RR_MAX' && e.annotation_symbol !== '+')
  const pvcEvents = flagEvents.filter((e) => e.annotation_symbol === 'V')
  const otherEvents = flagEvents.filter((e) => e.annotation_symbol !== 'V')
  const evidenceStrips = [
    ...pvcEvents.slice(0, 1),
    ...otherEvents.slice(0, 2),
    ...(longestEv ? [longestEv] : []),
  ].filter((e) => e.strip_path)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className={`text-xl font-semibold ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#17324D' }}>
            {t.reportsTitle}
          </h1>
          <p className={`text-sm mt-0.5 ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#5E6B75' }}>
            {t.reportsSubtitle}
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {!lockedByApproval && (
            <>
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  runAction(
                    () => api.generateReport(recordingId, false),
                    'Deterministic English and Kannada draft regenerated from verified JSON.',
                  )
                }
                className="clinical-btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5 cursor-pointer"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                {tr('Regenerate deterministic')}
              </button>

              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  runAction(
                    () => api.generateReport(recordingId, true),
                    'Optional LLM wording requested (falls back automatically if disabled or invalid).',
                  )
                }
                className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                title={
                  llmInfo?.llm_enabled
                    ? tr('Try optional LLM wording ({provider}: {model})', { provider: llmInfo.provider, model: llmInfo.model })
                    : tr('LLM disabled in .env — safely falls back to deterministic template')
                }
              >
                {tr('Try optional LLM wording')}
              </button>
            </>
          )}

          <a
            href={api.reportHtmlUrl(recordingId)}
            target="_blank"
            rel="noreferrer"
            className="clinical-btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            {tr('Print-ready HTML')}
          </a>

          <a
            href={api.reportPdfUrl(recordingId)}
            className="clinical-btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" />
            {tr('Download PDF')}
          </a>
        </div>
      </div>

      {message && (
        <div
          className="px-4 py-2.5 rounded border flex items-start gap-2 text-xs"
          style={{
            backgroundColor: message.type === 'ok' ? '#EEF6F2' : '#FAEEEE',
            borderColor: message.type === 'ok' ? '#BDD8C9' : '#E4BDBD',
            color: message.type === 'ok' ? '#285C43' : '#8C2F2F',
          }}
        >
          {message.type === 'ok' ? (
            <CheckCircle2 className="w-4 h-4 shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 shrink-0" />
          )}
          <span>{tr(message.text)}</span>
        </div>
      )}

      {/* Provenance & Validation Bar */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-7 clinical-card p-4 grid grid-cols-2 xl:grid-cols-4 gap-3 text-xs min-w-0">
          <div className="min-w-0">
            <div style={{ color: '#5E6B75' }}>{tr('Recording ID')}</div>
            <div className="font-semibold mt-0.5 tabular-nums truncate" style={{ color: '#17324D' }}>
              {summary.recording_id}
            </div>
          </div>
          <div className="min-w-0">
            <div style={{ color: '#5E6B75' }}>{tr('Dataset / Rate')}</div>
            <div className="font-semibold mt-0.5 tabular-nums" style={{ color: '#263238' }}>
              MIT-BIH · {summary.sampling_frequency_hz} Hz
            </div>
          </div>
          <div className="min-w-0">
            <div style={{ color: '#5E6B75' }}>{tr('Generator / Version')}</div>
            <div className="font-semibold mt-0.5 break-words" style={{ color: '#263238' }}>
              {report.generator_mode} ({report.report_version})
            </div>
          </div>
          <div className="min-w-0">
            <div style={{ color: '#5E6B75' }}>{tr('Review status')}</div>
            <div className="mt-0.5">
              <StatusBadge status={report.report_status} />
            </div>
          </div>
          <div className="col-span-2 xl:col-span-4 pt-2 border-t text-[11px] flex flex-wrap items-center gap-x-4 gap-y-1.5" style={{ borderColor: '#EEF2F5', color: '#5E6B75' }}>
            <span className="inline-flex items-center gap-1.5">
              {tr('Hand-over:')} <StatusBadge status={handoverStatus} />
            </span>
            <span>{tr('Event source:')} <strong style={{ color: '#263238' }}>{summary.event_source_version}</strong></span>
            <span>{tr('Duration:')} <strong style={{ color: '#263238' }}>{summary.duration_seconds} s</strong></span>
            <span>JSON SHA-256: <strong className="tabular-nums" style={{ color: '#263238' }}>{(summary.source_json_hash || '').slice(0, 12)}</strong></span>
            <span>{tr('LLM status:')} <strong style={{ color: '#263238' }}>{tr(report.llm_status || 'not_requested')}</strong></span>
          </div>
        </div>

        {/* Numeric Consistency Validator Card */}
        <div className="lg:col-span-5 clinical-card p-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide" style={{ color: '#17324D' }}>
              <ShieldCheck className="w-4 h-4" style={{ color: '#2E6F73' }} />
              {tr('Numeric Consistency Check')}
            </div>
            <StatusBadge
              status={validation?.passed ? 'approved' : 'needs_further_review'}
              label={validation?.passed ? tr('Verified match') : tr('Validation issues')}
            />
          </div>

          <div className="mt-2.5 grid grid-cols-3 gap-2 text-xs tabular-nums">
            <div className="p-2 rounded border" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2' }}>
              <div style={{ color: '#5E6B75' }}>{tr('Consistency')}</div>
              <div className="font-semibold text-sm mt-0.5" style={{ color: '#17324D' }}>
                {validation?.numeric_consistency_percent ?? '—'}%
              </div>
            </div>
            <div className="p-2 rounded border" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2' }}>
              <div style={{ color: '#5E6B75' }}>{tr('Numbers')}</div>
              <div className="font-semibold text-sm mt-0.5" style={{ color: '#17324D' }}>
                {validation?.total_numbers_matched ?? 0} / {validation?.total_numbers_checked ?? 0}
              </div>
            </div>
            <div className="p-2 rounded border" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2' }}>
              <div style={{ color: '#5E6B75' }}>{tr('Field checks')}</div>
              <div className="font-semibold text-sm mt-0.5" style={{ color: '#17324D' }}>
                {validation?.total_fields_matched ?? 0} / {validation?.total_fields_checked ?? 0}
              </div>
            </div>
          </div>
          <div className="mt-2 text-[11px]" style={{ color: '#5E6B75' }}>
            {tr('Safety notice:')}{' '}
            <strong
              style={{
                color:
                  validation?.english?.safety_statement_present && validation?.kannada?.safety_statement_present
                    ? '#285C43'
                    : '#8C2F2F',
              }}
            >
              {validation?.english?.safety_statement_present && validation?.kannada?.safety_statement_present
                ? tr('EN + KN verified')
                : tr('Missing')}
            </strong>
            {' · '}{tr('Checks draft numbers match source JSON (not diagnostic accuracy).')}
          </div>

          {validation?.issues && validation.issues.length > 0 && (
            <ul className="mt-2 text-xs space-y-1" style={{ color: '#8C2F2F' }}>
              {validation.issues.map((iss, i) => (
                <li key={i}>• {iss}</li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Main hospital-style report document */}
      <div className="clinical-card overflow-hidden">
        {/* Language Tabs */}
        <div
          className="px-4 pt-3 border-b flex items-center justify-between gap-3 flex-wrap"
          style={{ borderColor: '#D9E1E6', backgroundColor: '#F5F7F8' }}
        >
          <div className="flex gap-1">
            <button
              type="button"
              onClick={() => setTab('en')}
              className="px-4 py-2 text-xs font-semibold border-t border-l border-r rounded-t cursor-pointer"
              style={{
                backgroundColor: tab === 'en' ? '#FFFFFF' : 'transparent',
                borderColor: tab === 'en' ? '#D9E1E6' : 'transparent',
                color: tab === 'en' ? '#17324D' : '#5E6B75',
                marginBottom: '-1px',
              }}
            >
              {tr('English')}
            </button>
            <button
              type="button"
              onClick={() => setTab('kn')}
              className="px-4 py-2 text-xs font-semibold border-t border-l border-r rounded-t cursor-pointer kn-text"
              style={{
                backgroundColor: tab === 'kn' ? '#FFFFFF' : 'transparent',
                borderColor: tab === 'kn' ? '#D9E1E6' : 'transparent',
                color: tab === 'kn' ? '#17324D' : '#5E6B75',
                marginBottom: '-1px',
              }}
            >
              ಕನ್ನಡ
            </button>
          </div>

          {isCardiologist && (
            <button
              type="button"
              onClick={() => setEditing((v) => !v)}
              className="clinical-btn-secondary px-3 py-1 mb-2 text-xs cursor-pointer"
            >
              {editing ? tr('Cancel editing') : tr('Edit report')}
            </button>
          )}
        </div>

        <div className="p-5 space-y-5 bg-white">
          {/* Optional draft_checker-verified English summary above the normal report */}
          {tab === 'en' && report.ai_summary && (
            <div
              className="px-4 py-3 rounded border text-sm"
              style={{ backgroundColor: '#EAF2F7', borderColor: '#C6D8E4', color: '#17324D' }}
            >
              <div className="text-[11px] font-semibold uppercase tracking-wide mb-1" style={{ color: '#2E6F73' }}>
                {tr('AI-worded summary (placeholder-verified English only)')}
              </div>
              <p className="m-0 leading-relaxed">{report.ai_summary}</p>
            </div>
          )}

          {/* Structured draft text */}
          {editing ? (
            <div className="space-y-3">
              <div className="text-xs" style={{ color: '#5E6B75' }}>
                {tr('Edits are checked against the verified source JSON. Changing or inventing numbers will block approval until corrected.')}
              </div>
              {tab === 'en' ? (
                <textarea
                  rows={16}
                  value={enDraft}
                  onChange={(e) => setEnDraft(e.target.value)}
                  className="clinical-input w-full p-3.5 text-sm leading-relaxed"
                  lang="en"
                />
              ) : (
                <textarea
                  rows={16}
                  value={knDraft}
                  onChange={(e) => setKnDraft(e.target.value)}
                  className="clinical-input w-full p-3.5 text-sm leading-relaxed kn-text"
                  lang="kn"
                />
              )}
            </div>
          ) : (
            <pre
              className={`whitespace-pre-wrap break-words text-sm leading-relaxed p-4 rounded border m-0 ${
                tab === 'kn' ? 'kn-text' : ''
              }`}
              style={{
                backgroundColor: '#FAFBFB',
                borderColor: '#E8EEF2',
                color: '#263238',
                fontFamily:
                  tab === 'kn'
                    ? "'Noto Sans Kannada', 'Nirmala UI', 'Inter', Arial, sans-serif"
                    : "'Inter', 'Segoe UI', Arial, sans-serif",
              }}
              lang={tab === 'kn' ? 'kn' : 'en'}
            >
              {tab === 'en' ? report.english_text : report.kannada_text}
            </pre>
          )}

          {/* Embedded ECG evidence strips */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide mb-2.5" style={{ color: '#17324D' }}>
              {tr('ECG Evidence Strips (')}{evidenceStrips.length})
            </h3>
            {evidenceStrips.length === 0 ? (
              <p className="text-xs" style={{ color: '#5E6B75' }}>
                {tr('No evidence strips available.')}
              </p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {evidenceStrips.map((ev) => (
                  <div key={ev.id} className="border rounded p-2.5" style={{ borderColor: '#D9E1E6' }}>
                    <div className="flex items-center justify-between text-xs mb-1.5">
                      <span className="font-medium" style={{ color: '#17324D' }}>
                        {tr(ev.label)}
                      </span>
                      <span className="tabular-nums" style={{ color: '#5E6B75' }}>
                        {formatSecondsToClock(ev.time_seconds)} ({ev.time_seconds}s)
                      </span>
                    </div>
                    <img
                      src={ev.strip_path}
                      alt={tr('{label} strip', { label: tr(ev.label) })}
                      className="w-full h-auto block"
                    />
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Reviewer comment + clinical workflow actions */}
          <div className="pt-4 border-t space-y-3" style={{ borderColor: '#E8EEF2' }}>
            <div>
              <label htmlFor="report-comment" className="block text-xs font-medium mb-1" style={{ color: '#263238' }}>
                {tr('Reviewer note / approval comment')}
              </label>
              <textarea
                id="report-comment"
                rows={2}
                value={comment}
                disabled={lockedByApproval}
                onChange={(e) => setComment(e.target.value)}
                placeholder={tr('Add reviewer note before saving, approving, or sending for further review…')}
                className="clinical-input w-full px-3 py-2 text-sm resize-y"
              />
            </div>

            {lockedByApproval && (
              <div
                className="px-3 py-2 rounded border text-xs"
                style={{ backgroundColor: '#F5F7F8', borderColor: '#D9E1E6', color: '#5E6B75' }}
              >
                {tr('Report approved. Only the cardiologist can change this recording.')}
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                {isTechnician && !isApproved && !report.sent_at && report.report_status !== 'requires_reprocessing' && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      runAction(
                        () => api.sendToCardiologist(recordingId, comment),
                        'Report sent to cardiologist.',
                      )
                    }
                    className="clinical-btn-primary px-3 py-1.5 text-xs cursor-pointer"
                  >
                    {tr('Send to cardiologist')}
                  </button>
                )}

                {isTechnician && !isApproved && report.sent_at && (
                  <StatusBadge status="waiting_cardiologist" />
                )}

                {isCardiologist && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      runAction(
                        () => api.saveReport(recordingId, enDraft, knDraft, comment),
                        'Draft saved and validated against verified JSON.',
                      )
                    }
                    className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                  >
                    {tr('Save draft')}
                  </button>
                )}

                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    runAction(
                      () => api.validateReport(recordingId, enDraft, knDraft),
                      'Numeric consistency check completed.',
                    )
                  }
                  className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                >
                  {tr('Run validator')}
                </button>

                {isCardiologist && (
                  <>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        const unreviewed = summary.unreviewed_flagged_beat_count ?? 0
                        if (
                          unreviewed > 0 &&
                          !window.confirm(
                            tr('{n} flagged beat(s) have not been reviewed yet. Confirm approval of this research draft?', { n: unreviewed }),
                          )
                        ) {
                          return
                        }
                        runAction(
                          () => api.approveReport(recordingId, comment),
                          'Report status updated to Approved (simulated research-prototype sign-off).',
                        )
                      }}
                      className="clinical-btn-primary px-3 py-1.5 text-xs cursor-pointer"
                    >
                      {tr('Approve report')}
                    </button>

                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        runAction(
                          () => api.requestFurtherReview(recordingId, comment, false),
                          'Report sent back to technician.',
                        )
                      }
                      className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                    >
                      {tr('Send back to technician')}
                    </button>

                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        runAction(
                          () => api.requestFurtherReview(recordingId, comment, true),
                          'Report marked as requiring reprocessing.',
                        )
                      }
                      className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                    >
                      {tr('Mark for reprocessing')}
                    </button>
                  </>
                )}
              </div>
            </div>

            <div
              className="text-xs px-3 py-2 rounded border"
              style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2', color: '#5E6B75' }}
            >
              {tr('This is an automatically generated research draft based on analysed ECG data. It requires review and approval by a qualified cardiologist. It is not a final diagnosis. Kannada phrasing awaits native bilingual clinician verification before any clinical use.')}
            </div>
          </div>
        </div>
      </div>

      {/* Collapsible Audit Trail */}
      <div className="clinical-card overflow-hidden">
        <button
          type="button"
          onClick={() => setShowAudit((v) => !v)}
          className="w-full px-4 py-3 text-left flex items-center justify-between text-xs font-semibold uppercase tracking-wide cursor-pointer"
          style={{ color: '#17324D', backgroundColor: '#FFFFFF' }}
        >
          <span>{tr('Audit Trail (')}{auditTrail.length} {tr('entries)')}</span>
          <span style={{ color: '#5E6B75' }}>{showAudit ? tr('Hide') : tr('Show')}</span>
        </button>

        {showAudit && (
          <div className="border-t overflow-x-auto" style={{ borderColor: '#E8EEF2' }}>
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr style={{ backgroundColor: '#F5F7F8', color: '#5E6B75' }}>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>{tr('Timestamp (UTC)')}</th>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>{tr('Action')}</th>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>{tr('Actor')}</th>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>{tr('Details')}</th>
                </tr>
              </thead>
              <tbody>
                {auditTrail.map((entry) => (
                  <tr key={entry.id} className="border-b last:border-b-0" style={{ borderColor: '#EEF2F5' }}>
                    <td className="py-2 px-4 tabular-nums whitespace-nowrap" style={{ color: '#5E6B75' }}>
                      {entry.created_at}
                    </td>
                    <td className="py-2 px-4 font-medium" style={{ color: '#17324D' }}>
                      {tr(entry.action)}
                    </td>
                    <td className="py-2 px-4" style={{ color: '#5E6B75' }}>
                      {tr(entry.actor)}
                    </td>
                    <td className="py-2 px-4 font-mono text-[11px]" style={{ color: '#5E6B75' }}>
                      {JSON.stringify(entry.details)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
