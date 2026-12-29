import { useEffect, useMemo, useState } from 'react'
import { Check, ChevronLeft, ChevronRight, Info } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import { api } from '../services/api'
import {
  UI_STRINGS,
  formatSecondsToClock,
  humanizeEvidenceSource,
  humanizeSignalQuality,
  tr,
} from '../data/i18n'

const PAGE_SIZE = 25

const matchesFilters = (event, status, type) =>
  (status === 'all' || event.review_status === status) && (type === 'all' || event.label === type)

export default function EventReview({
  language,
  role = 'technician',
  summary,
  events,
  selectedEventId,
  onSelectEvent,
  onSaveEventReview,
}) {
  const t = UI_STRINGS[language] || UI_STRINGS.en
  const lockedByApproval = role === 'technician' && summary?.report_status === 'approved'
  const [filterStatus, setFilterStatus] = useState('all')
  const [filterType, setFilterType] = useState('all')
  const [page, setPage] = useState(0)
  const [comment, setComment] = useState('')
  const [saving, setSaving] = useState(false)
  const [feedback, setFeedback] = useState('')
  const [stripOverride, setStripOverride] = useState({})
  const [stripLoading, setStripLoading] = useState(false)

  const filteredEvents = useMemo(
    () => events.filter((e) => matchesFilters(e, filterStatus, filterType)),
    [events, filterStatus, filterType],
  )

  const typeCounts = useMemo(() => {
    const counts = new Map()
    events.forEach((e) => counts.set(e.label, (counts.get(e.label) || 0) + 1))
    return [...counts.entries()]
  }, [events])

  const totalPages = Math.max(1, Math.ceil(filteredEvents.length / PAGE_SIZE))
  const safePage = Math.min(page, totalPages - 1)
  const pageEvents = useMemo(() => {
    const start = safePage * PAGE_SIZE
    return filteredEvents.slice(start, start + PAGE_SIZE)
  }, [filteredEvents, safePage])

  const activeEvent = useMemo(() => {
    return (
      events.find((e) => e.id === selectedEventId) ||
      pageEvents[0] ||
      filteredEvents[0] ||
      events[0] ||
      null
    )
  }, [events, pageEvents, filteredEvents, selectedEventId])

  useEffect(() => {
    setPage(0)
    setFilterType('all')
  }, [summary?.recording_id])

  useEffect(() => {
    if (!selectedEventId) return
    const idx = filteredEvents.findIndex((e) => e.id === selectedEventId)
    if (idx >= 0) {
      const targetPage = Math.floor(idx / PAGE_SIZE)
      setPage(targetPage)
    }
  }, [selectedEventId, filteredEvents])

  useEffect(() => {
    if (activeEvent) {
      setComment(activeEvent.reviewer_comment || '')
      setFeedback('')
    }
  }, [activeEvent?.id, activeEvent?.reviewer_comment])

  useEffect(() => {
    if (!activeEvent) return
    if (activeEvent.strip_path || stripOverride[activeEvent.id]) return
    let cancelled = false
    setStripLoading(true)
    api
      .getEventDetail(activeEvent.id)
      .then((detail) => {
        if (!cancelled && detail?.strip_path) {
          setStripOverride((prev) => ({ ...prev, [activeEvent.id]: detail.strip_path }))
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setStripLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [activeEvent?.id, activeEvent?.strip_path, stripOverride])

  const activeStripPath = activeEvent ? activeEvent.strip_path || stripOverride[activeEvent.id] || null : null

  // Keep the open event if the new filters still include it; otherwise open the first match.
  const changeFilters = (status, type) => {
    setFilterStatus(status)
    setFilterType(type)
    const next = events.filter((e) => matchesFilters(e, status, type))
    const keep = next.find((e) => e.id === activeEvent?.id) || next[0]
    if (keep) onSelectEvent(keep.id)
    else setPage(0)
  }

  const handleAction = async (nextStatus) => {
    if (!activeEvent) return
    setSaving(true)
    setFeedback('')
    try {
      await onSaveEventReview(activeEvent.id, nextStatus, comment)
      setFeedback('Review status and comment saved.')
    } catch (err) {
      setFeedback(err.message || 'Failed to save review.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className={`text-xl font-semibold ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#17324D' }}>
          {t.eventsTitle}
        </h1>
        <p className={`text-sm mt-0.5 ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#5E6B75' }}>
          {t.eventsSubtitle}
        </p>
      </div>

      {!summary || events.length === 0 ? (
        <div className="clinical-card p-6 text-sm" style={{ color: '#5E6B75' }}>
          {tr('No events available for review. Select and process a public ECG recording first.')}
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          {/* Left panel: scrollable event list */}
          <div className="lg:col-span-4 clinical-card overflow-hidden">
            <div className="px-3.5 py-3 border-b space-y-2" style={{ borderColor: '#E8EEF2' }}>
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide" style={{ color: '#17324D' }}>
                  {tr('Event Queue (')}{filteredEvents.length})
                </span>
              </div>
              <div className="grid grid-cols-1 gap-2">
                <select
                  value={filterStatus}
                  onChange={(e) => changeFilters(e.target.value, filterType)}
                  className="clinical-input px-2 py-1 text-xs w-full min-w-0"
                  aria-label={tr('Filter events by review status')}
                >
                  <option value="all">{tr('All statuses')}</option>
                  <option value="pending">{tr('Pending review')}</option>
                  <option value="confirmed_for_review">{tr('Confirmed for review')}</option>
                  <option value="marked_noise">{tr('Marked as noise')}</option>
                  <option value="needs_further_review">{tr('Needs further review')}</option>
                </select>
                <select
                  value={filterType}
                  onChange={(e) => changeFilters(filterStatus, e.target.value)}
                  className="clinical-input px-2 py-1 text-xs w-full min-w-0"
                  aria-label={tr('Filter events by event type')}
                >
                  <option value="all">{tr('All event types')}</option>
                  {typeCounts.map(([label, count]) => (
                    <option key={label} value={label}>
                      {tr(label)} ({count})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="max-h-[560px] overflow-y-auto divide-y" style={{ borderColor: '#EEF2F5' }}>
              {pageEvents.length === 0 ? (
                <div className="p-4 text-xs" style={{ color: '#5E6B75' }}>
                  {tr('No events match this filter.')}
                </div>
              ) : (
                pageEvents.map((ev) => {
                  const selected = activeEvent && ev.id === activeEvent.id
                  return (
                    <button
                      key={ev.id}
                      type="button"
                      onClick={() => onSelectEvent(ev.id)}
                      className="w-full text-left px-3.5 py-3 cursor-pointer transition-colors"
                      style={{
                        backgroundColor: selected ? '#EAF2F7' : '#FFFFFF',
                        borderLeft: selected ? '3px solid #17324D' : '3px solid transparent',
                      }}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold tabular-nums" style={{ color: '#17324D' }}>
                          {formatSecondsToClock(ev.time_seconds)}
                          <span className="font-normal ml-1.5" style={{ color: '#5E6B75' }}>
                            ({ev.time_seconds}s)
                          </span>
                        </span>
                        <StatusBadge status={ev.review_status} />
                      </div>
                      <div className="text-xs font-medium mt-1" style={{ color: '#263238' }}>
                        {tr(ev.label)}
                      </div>
                      <div className="text-[11px] mt-0.5 flex items-center justify-between" style={{ color: '#5E6B75' }}>
                        <span>{humanizeEvidenceSource(ev.evidence_source)}</span>
                        <span>{humanizeSignalQuality(ev.signal_quality)}</span>
                      </div>
                    </button>
                  )
                })
              )}
            </div>
            {filteredEvents.length > PAGE_SIZE && (
              <div
                className="px-3.5 py-2.5 border-t flex items-center justify-between text-xs"
                style={{ borderColor: '#E8EEF2', backgroundColor: '#F5F7F8', color: '#5E6B75' }}
              >
                <button
                  type="button"
                  disabled={safePage === 0}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  className="clinical-btn-secondary px-2 py-1 text-xs inline-flex items-center gap-1 cursor-pointer"
                >
                  <ChevronLeft className="w-3.5 h-3.5" /> {tr('Prev')}
                </button>
                <span className="tabular-nums">
                  {safePage * PAGE_SIZE + 1}–{Math.min((safePage + 1) * PAGE_SIZE, filteredEvents.length)} {tr('of')}{' '}
                  {filteredEvents.length}
                </span>
                <button
                  type="button"
                  disabled={safePage >= totalPages - 1}
                  onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                  className="clinical-btn-secondary px-2 py-1 text-xs inline-flex items-center gap-1 cursor-pointer"
                >
                  {tr('Next')} <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>

          {/* Right panel: ECG strip + metadata + review controls */}
          <div className="lg:col-span-8 space-y-4">
            {activeEvent && (
              <>
                <div className="clinical-card overflow-hidden">
                  <div
                    className="px-4 py-3 border-b flex flex-wrap items-start justify-between gap-2"
                    style={{ borderColor: '#E8EEF2' }}
                  >
                    <div>
                      <h2 className="text-base font-semibold" style={{ color: '#17324D' }}>
                        {tr(activeEvent.label)}
                      </h2>
                      <p className="text-xs tabular-nums mt-0.5" style={{ color: '#5E6B75' }}>
                        {tr('Recording:')} {summary.recording_id} {tr('· Timestamp:')} {formatSecondsToClock(activeEvent.time_seconds)} (
                        {activeEvent.time_seconds} {tr('s) · Sample:')} {activeEvent.sample?.toLocaleString()}
                      </p>
                    </div>
                    <StatusBadge status={activeEvent.review_status} />
                  </div>

                  {/* Real Matplotlib ECG evidence strip */}
                  <div className="p-4 bg-white">
                    {activeStripPath ? (
                      <div className="border rounded p-2" style={{ borderColor: '#D9E1E6' }}>
                        <img
                          src={activeStripPath}
                          alt={tr('ECG strip for {label} at {time} seconds', { label: tr(activeEvent.label), time: activeEvent.time_seconds })}
                          className="w-full h-auto block"
                        />
                      </div>
                    ) : stripLoading ? (
                      <div
                        className="h-44 border rounded flex items-center justify-center text-xs"
                        style={{ borderColor: '#D9E1E6', color: '#5E6B75' }}
                      >
                        {tr('Rendering ECG strip on demand…')}
                      </div>
                    ) : (
                      <div
                        className="h-44 border rounded flex items-center justify-center text-xs"
                        style={{ borderColor: '#D9E1E6', color: '#5E6B75' }}
                      >
                        {tr('ECG strip image unavailable for this event.')}
                      </div>
                    )}

                    {/* Evidence source notice */}
                    <div
                      className="mt-3 px-3 py-2 rounded border flex items-start gap-2 text-xs"
                      style={{ backgroundColor: '#F5F7F8', borderColor: '#D9E1E6', color: '#263238' }}
                    >
                      <Info className="w-3.5 h-3.5 shrink-0 mt-0.5" style={{ color: '#2E6F73' }} />
                      <div>
                        {activeEvent.confidence === null || activeEvent.confidence === undefined ? (
                          <span>
                            <strong>{tr('Evidence source:')}</strong>{' '}
                            {activeEvent.evidence_source === 'public_annotation'
                              ? tr('public annotation; model confidence unavailable.')
                              : tr('bounded bandpass peak detector; model confidence unavailable.')}{' '}
                            {tr('Always verify the waveform strip before clinical interpretation.')}
                          </span>
                        ) : (
                          <span>
                            <strong>{tr('Model confidence:')}</strong> {activeEvent.confidence} {tr('(a model output, not clinical certainty).')}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Metadata + reviewer form */}
                <div className="clinical-card p-4 space-y-4">
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    <div className="p-2.5 rounded border" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2' }}>
                      <div style={{ color: '#5E6B75' }}>{tr('Event symbol')}</div>
                      <div className="font-semibold mt-0.5" style={{ color: '#17324D' }}>
                        {activeEvent.annotation_symbol || '—'}
                      </div>
                    </div>
                    <div className="p-2.5 rounded border" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2' }}>
                      <div style={{ color: '#5E6B75' }}>{tr('Source version')}</div>
                      <div className="font-semibold mt-0.5 break-all text-[11px]" style={{ color: '#17324D' }}>
                        {summary.event_source_version}
                      </div>
                    </div>
                    <div className="p-2.5 rounded border" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2' }}>
                      <div style={{ color: '#5E6B75' }}>{tr('Signal quality')}</div>
                      <div className="font-semibold mt-0.5" style={{ color: '#17324D' }}>
                        {humanizeSignalQuality(activeEvent.signal_quality)}
                      </div>
                    </div>
                    <div className="p-2.5 rounded border" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2' }}>
                      <div style={{ color: '#5E6B75' }}>{tr('Confidence')}</div>
                      <div className="font-semibold mt-0.5" style={{ color: '#17324D' }}>
                        {activeEvent.confidence ?? tr('Unavailable')}
                      </div>
                    </div>
                  </div>

                  {activeEvent.metadata?.note && (
                    <div className="text-xs" style={{ color: '#5E6B75' }}>
                      <strong className="font-medium" style={{ color: '#263238' }}>{tr('Detail:')} </strong>
                      {tr(activeEvent.metadata.note)}
                    </div>
                  )}

                  <div>
                    <label htmlFor="reviewer-comment" className="block text-xs font-medium mb-1.5" style={{ color: '#263238' }}>
                      {tr('Reviewer comment')}
                    </label>
                    <textarea
                      id="reviewer-comment"
                      rows={3}
                      value={comment}
                      disabled={lockedByApproval}
                      onChange={(e) => setComment(e.target.value)}
                      placeholder={tr('Record observation about waveform morphology, noise, or missed beats…')}
                      className="clinical-input w-full px-3 py-2 text-sm resize-y"
                    />
                  </div>

                  {lockedByApproval ? (
                    <div
                      className="px-3 py-2 rounded border text-xs"
                      style={{ backgroundColor: '#F5F7F8', borderColor: '#D9E1E6', color: '#5E6B75' }}
                    >
                      {tr('Report approved. Only the cardiologist can change this recording.')}
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => handleAction('confirmed_for_review')}
                        className="clinical-btn-primary px-3 py-1.5 text-xs cursor-pointer"
                      >
                        {tr('Confirm for review')}
                      </button>
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => handleAction('marked_noise')}
                        className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                      >
                        {tr('Mark as noise or invalid')}
                      </button>
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => handleAction('needs_further_review')}
                        className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                      >
                        {tr('Needs further review')}
                      </button>
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => handleAction(activeEvent.review_status || 'pending')}
                        className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                      >
                        {tr('Save reviewer comment')}
                      </button>
                    </div>
                  )}

                  {feedback && (
                    <div className="text-xs flex items-center gap-1.5" style={{ color: '#285C43' }}>
                      <Check className="w-3.5 h-3.5" />
                      <span>{tr(feedback)}</span>
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
