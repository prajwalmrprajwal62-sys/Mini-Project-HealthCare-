import { useEffect, useMemo, useState } from 'react'
import { Check, Info } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import {
  UI_STRINGS,
  formatSecondsToClock,
  humanizeEvidenceSource,
  humanizeSignalQuality,
} from '../data/i18n'

export default function EventReview({
  language,
  summary,
  events,
  selectedEventId,
  onSelectEvent,
  onSaveEventReview,
}) {
  const t = UI_STRINGS[language] || UI_STRINGS.en
  const [filterStatus, setFilterStatus] = useState('all')
  const [comment, setComment] = useState('')
  const [saving, setSaving] = useState(false)
  const [feedback, setFeedback] = useState('')

  const filteredEvents = useMemo(() => {
    if (filterStatus === 'all') return events
    return events.filter((e) => e.review_status === filterStatus)
  }, [events, filterStatus])

  const activeEvent = useMemo(() => {
    return (
      events.find((e) => e.id === selectedEventId) ||
      filteredEvents[0] ||
      events[0] ||
      null
    )
  }, [events, filteredEvents, selectedEventId])

  useEffect(() => {
    if (activeEvent) {
      setComment(activeEvent.reviewer_comment || '')
      setFeedback('')
    }
  }, [activeEvent?.id, activeEvent?.reviewer_comment])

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
          No events available for review. Select and process a public ECG recording first.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          {/* Left panel: scrollable event list */}
          <div className="lg:col-span-4 clinical-card overflow-hidden">
            <div className="px-3.5 py-3 border-b space-y-2" style={{ borderColor: '#E8EEF2' }}>
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide" style={{ color: '#17324D' }}>
                  Event Queue ({filteredEvents.length})
                </span>
                <select
                  value={filterStatus}
                  onChange={(e) => setFilterStatus(e.target.value)}
                  className="clinical-input px-2 py-1 text-xs"
                  aria-label="Filter events by review status"
                >
                  <option value="all">All statuses</option>
                  <option value="pending">Pending review</option>
                  <option value="confirmed_for_review">Confirmed for review</option>
                  <option value="marked_noise">Marked as noise</option>
                  <option value="needs_further_review">Needs further review</option>
                </select>
              </div>
            </div>

            <div className="max-h-[620px] overflow-y-auto divide-y" style={{ borderColor: '#EEF2F5' }}>
              {filteredEvents.length === 0 ? (
                <div className="p-4 text-xs" style={{ color: '#5E6B75' }}>
                  No events match this filter.
                </div>
              ) : (
                filteredEvents.map((ev) => {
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
                        {ev.label}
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
                        {activeEvent.label}
                      </h2>
                      <p className="text-xs tabular-nums mt-0.5" style={{ color: '#5E6B75' }}>
                        Recording: {summary.recording_id} · Timestamp: {formatSecondsToClock(activeEvent.time_seconds)} (
                        {activeEvent.time_seconds} s) · Sample: {activeEvent.sample?.toLocaleString()}
                      </p>
                    </div>
                    <StatusBadge status={activeEvent.review_status} />
                  </div>

                  {/* Real Matplotlib ECG evidence strip */}
                  <div className="p-4 bg-white">
                    {activeEvent.strip_path ? (
                      <div className="border rounded p-2" style={{ borderColor: '#D9E1E6' }}>
                        <img
                          src={activeEvent.strip_path}
                          alt={`ECG strip for ${activeEvent.label} at ${activeEvent.time_seconds} seconds`}
                          className="w-full h-auto block"
                        />
                      </div>
                    ) : (
                      <div
                        className="h-44 border rounded flex items-center justify-center text-xs"
                        style={{ borderColor: '#D9E1E6', color: '#5E6B75' }}
                      >
                        ECG strip image unavailable for this event.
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
                            <strong>Evidence source:</strong>{' '}
                            {activeEvent.evidence_source === 'public_annotation'
                              ? 'public annotation; model confidence unavailable.'
                              : 'bounded bandpass peak detector; model confidence unavailable.'}{' '}
                            Always verify the waveform strip before clinical interpretation.
                          </span>
                        ) : (
                          <span>
                            <strong>Model confidence:</strong> {activeEvent.confidence} (a model output, not clinical certainty).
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
                      <div style={{ color: '#5E6B75' }}>Event symbol</div>
                      <div className="font-semibold mt-0.5" style={{ color: '#17324D' }}>
                        {activeEvent.annotation_symbol || '—'}
                      </div>
                    </div>
                    <div className="p-2.5 rounded border" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2' }}>
                      <div style={{ color: '#5E6B75' }}>Source version</div>
                      <div className="font-semibold mt-0.5 break-all text-[11px]" style={{ color: '#17324D' }}>
                        {summary.event_source_version}
                      </div>
                    </div>
                    <div className="p-2.5 rounded border" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2' }}>
                      <div style={{ color: '#5E6B75' }}>Signal quality</div>
                      <div className="font-semibold mt-0.5" style={{ color: '#17324D' }}>
                        {humanizeSignalQuality(activeEvent.signal_quality)}
                      </div>
                    </div>
                    <div className="p-2.5 rounded border" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2' }}>
                      <div style={{ color: '#5E6B75' }}>Confidence</div>
                      <div className="font-semibold mt-0.5" style={{ color: '#17324D' }}>
                        {activeEvent.confidence ?? 'Unavailable'}
                      </div>
                    </div>
                  </div>

                  {activeEvent.metadata?.note && (
                    <div className="text-xs" style={{ color: '#5E6B75' }}>
                      <strong className="font-medium" style={{ color: '#263238' }}>Detail: </strong>
                      {activeEvent.metadata.note}
                    </div>
                  )}

                  <div>
                    <label htmlFor="reviewer-comment" className="block text-xs font-medium mb-1.5" style={{ color: '#263238' }}>
                      Reviewer comment
                    </label>
                    <textarea
                      id="reviewer-comment"
                      rows={3}
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                      placeholder="Record observation about waveform morphology, noise, or missed beats…"
                      className="clinical-input w-full px-3 py-2 text-sm resize-y"
                    />
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleAction('confirmed_for_review')}
                      className="clinical-btn-primary px-3 py-1.5 text-xs cursor-pointer"
                    >
                      Confirm for review
                    </button>
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleAction('marked_noise')}
                      className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                    >
                      Mark as noise or invalid
                    </button>
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleAction('needs_further_review')}
                      className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                    >
                      Needs further review
                    </button>
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleAction(activeEvent.review_status || 'pending')}
                      className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                    >
                      Save reviewer comment
                    </button>
                  </div>

                  {feedback && (
                    <div className="text-xs flex items-center gap-1.5" style={{ color: '#285C43' }}>
                      <Check className="w-3.5 h-3.5" />
                      <span>{feedback}</span>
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
