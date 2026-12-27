import { ArrowRight } from 'lucide-react'
import ECGWaveform from '../components/ECGWaveform'
import HeartRateTrendChart from '../components/HeartRateTrendChart'
import MetricCard from '../components/MetricCard'
import StatusBadge from '../components/StatusBadge'
import {
  UI_STRINGS,
  formatDurationLabel,
  formatSecondsToClock,
  humanizeEvidenceSource,
  humanizeSignalQuality,
} from '../data/i18n'

export default function Overview({
  language,
  summary,
  waveform,
  waveformLoading,
  startS,
  windowS,
  selectedEventId,
  onChangeStart,
  onChangeWindow,
  onSelectEventForReview,
  onSelectMarker,
  onNavigate,
}) {
  const t = UI_STRINGS[language] || UI_STRINGS.en

  if (!summary) {
    return (
      <div className="clinical-card p-6 text-sm" style={{ color: '#5E6B75' }}>
        <p className="font-medium" style={{ color: '#17324D' }}>
          No processed ECG recording loaded yet.
        </p>
        <p className="mt-1">
          Open <strong>ECG Recordings</strong> to select a public MIT-BIH demonstration record or upload a
          de-identified ECG file.
        </p>
        <button
          type="button"
          onClick={() => onNavigate('recordings')}
          className="clinical-btn-primary mt-4 px-4 py-2 text-xs cursor-pointer"
        >
          Go to ECG Recordings
        </button>
      </div>
    )
  }

  const events = summary.events || []
  const reviewedCount = summary.events_reviewed_count ?? events.filter((e) => e.review_status !== 'pending').length
  const pendingCount = summary.events_pending_count ?? events.filter((e) => e.review_status === 'pending').length
  const progressPct = events.length > 0 ? Math.round((reviewedCount / events.length) * 100) : 0

  return (
    <div className="space-y-5">
      {/* Page heading */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className={`text-xl font-semibold ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#17324D' }}>
            {t.overviewTitle}
          </h1>
          <p className={`text-sm mt-0.5 ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#5E6B75' }}>
            {t.overviewSubtitle}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onNavigate('recordings')}
            className="clinical-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
          >
            Switch recording
          </button>
          <button
            type="button"
            onClick={() => onNavigate('reports')}
            className="clinical-btn-primary px-3 py-1.5 text-xs cursor-pointer inline-flex items-center gap-1.5"
          >
            Open draft report
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* 4 compact summary cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3.5">
        <MetricCard
          label="Current recording"
          value={summary.recording_id}
          meta={`${summary.dataset} · ${summary.lead_name || 'Lead 1'}`}
        />
        <MetricCard
          label="Recording duration"
          value={formatDurationLabel(summary.duration_seconds)}
          meta={`${summary.duration_seconds} s · ${summary.sampling_frequency_hz} Hz · ${summary.channel_count} ch`}
        />
        <MetricCard
          label="Non-normal beats"
          value={`${summary.non_normal_beat_count ?? summary.flagged_event_total ?? events.length}`}
          meta={`${summary.noise_artifact_count ?? 0} signal-quality/artifact · ${summary.rhythm_marker_count ?? 0} rhythm marker · ${events.length} queued`}
        />
        <MetricCard label="Review status" meta={`${reviewedCount} reviewed · ${pendingCount} pending`}>
          <StatusBadge status={summary.report_status || 'pending_review'} />
        </MetricCard>
      </div>

      {/* ECG waveform overview */}
      <ECGWaveform
        waveform={waveform}
        loading={waveformLoading}
        startS={startS}
        windowS={windowS}
        durationS={summary.duration_seconds}
        selectedEventId={selectedEventId}
        onChangeStart={onChangeStart}
        onChangeWindow={onChangeWindow}
        onSelectMarker={onSelectMarker}
      />

      {/* Middle grid: Heart-rate summary + Review progress */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-8 clinical-card">
          <div
            className="px-4 py-3 border-b flex items-center justify-between gap-2"
            style={{ borderColor: '#E8EEF2' }}
          >
            <div>
              <h3 className="text-sm font-semibold" style={{ color: '#17324D' }}>
                Heart-Rate Summary
              </h3>
              <p className="text-xs" style={{ color: '#5E6B75' }}>
                One-minute mean heart rate derived from verified beat locations ({humanizeEvidenceSource(summary.evidence_source)})
              </p>
            </div>
            <span className="text-xs tabular-nums" style={{ color: '#5E6B75' }}>
              {summary.minute_hr_min_bpm ?? '—'} – {summary.minute_hr_max_bpm ?? '—'} bpm (1-min mean range)
            </span>
          </div>

          <div className="p-4 grid grid-cols-1 md:grid-cols-12 gap-4 items-center">
            <div className="md:col-span-5 space-y-2.5 text-sm">
              <div className="flex justify-between items-baseline gap-3 border-b pb-1.5" style={{ borderColor: '#EEF2F5' }}>
                <span style={{ color: '#5E6B75' }}>Average heart rate</span>
                <strong className="tabular-nums whitespace-nowrap" style={{ color: '#17324D' }}>
                  {summary.average_heart_rate_bpm ?? '—'} bpm
                </strong>
              </div>
              <div className="flex justify-between items-baseline gap-3 border-b pb-1.5" style={{ borderColor: '#EEF2F5' }}>
                <span style={{ color: '#5E6B75' }}>Minimum HR (beat-to-beat)</span>
                <strong className="tabular-nums whitespace-nowrap">{summary.minimum_heart_rate_bpm ?? '—'} bpm</strong>
              </div>
              <div className="flex justify-between items-baseline gap-3 border-b pb-1.5" style={{ borderColor: '#EEF2F5' }}>
                <span style={{ color: '#5E6B75' }}>Maximum HR (beat-to-beat)</span>
                <strong className="tabular-nums whitespace-nowrap">{summary.maximum_heart_rate_bpm ?? '—'} bpm</strong>
              </div>
              <div className="flex justify-between items-baseline gap-3 border-b pb-1.5" style={{ borderColor: '#EEF2F5' }}>
                <span style={{ color: '#5E6B75' }}>Total beats analysed</span>
                <strong className="tabular-nums whitespace-nowrap">{summary.number_of_beats?.toLocaleString() ?? '—'}</strong>
              </div>
              <div className="flex justify-between items-baseline gap-3 border-b pb-1.5" style={{ borderColor: '#EEF2F5' }}>
                <span style={{ color: '#5E6B75' }}>Longest detected R–R</span>
                <strong className="tabular-nums whitespace-nowrap">
                  {summary.longest_rr_seconds !== null && summary.longest_rr_seconds !== undefined
                    ? `${summary.longest_rr_seconds} s`
                    : 'Not available'}
                </strong>
              </div>
              <div className="flex justify-between items-baseline gap-3">
                <span style={{ color: '#5E6B75' }}>Signal quality</span>
                <strong className="tabular-nums whitespace-nowrap">
                  {summary.signal_quality !== null && summary.signal_quality !== undefined
                    ? `${summary.signal_quality}% usable`
                    : 'Not available'}
                </strong>
              </div>
              <p className="text-[11px] pt-1" style={{ color: '#5E6B75' }}>
                Min/max HR reflect single beat-to-beat intervals, not sustained rates. Signal quality is a heuristic
                2-second window estimate, not a clinically validated index.
              </p>
            </div>

            <div className="md:col-span-7">
              <HeartRateTrendChart series={summary.minute_hr_series} />
            </div>
          </div>
        </div>

        <div className="lg:col-span-4 clinical-card flex flex-col justify-between">
          <div>
            <div className="px-4 py-3 border-b" style={{ borderColor: '#E8EEF2' }}>
              <h3 className="text-sm font-semibold" style={{ color: '#17324D' }}>
                Review Progress
              </h3>
              <p className="text-xs" style={{ color: '#5E6B75' }}>
                Human verification status for this recording
              </p>
            </div>

            <div className="p-4 space-y-3 text-sm">
              <div className="flex justify-between">
                <span style={{ color: '#5E6B75' }}>Events queued for review</span>
                <strong className="tabular-nums">{events.length}</strong>
              </div>
              <div className="flex justify-between">
                <span style={{ color: '#5E6B75' }}>Events reviewed</span>
                <strong className="tabular-nums">{reviewedCount}</strong>
              </div>
              <div className="flex justify-between">
                <span style={{ color: '#5E6B75' }}>Events pending</span>
                <strong className="tabular-nums">{pendingCount}</strong>
              </div>

              <div className="pt-1">
                <div className="flex justify-between text-xs mb-1" style={{ color: '#5E6B75' }}>
                  <span>Event review completion</span>
                  <span className="tabular-nums">{progressPct}%</span>
                </div>
                <div className="h-2 w-full rounded overflow-hidden" style={{ backgroundColor: '#E8EEF2' }}>
                  <div
                    className="h-full transition-all"
                    style={{ width: `${progressPct}%`, backgroundColor: '#2E6F73' }}
                  />
                </div>
              </div>

              <div className="pt-2 border-t flex items-center justify-between" style={{ borderColor: '#EEF2F5' }}>
                <span style={{ color: '#5E6B75' }}>Report status</span>
                <StatusBadge status={summary.report_status || 'pending_review'} />
              </div>

              <div className="text-xs rounded border p-2.5" style={{ backgroundColor: '#F5F7F8', borderColor: '#E8EEF2', color: '#5E6B75' }}>
                <strong className="font-medium" style={{ color: '#263238' }}>Evidence note: </strong>
                {summary.evidence_source === 'public_annotation'
                  ? 'Events are read from public PhysioNet annotation files (.atr); model confidence is unavailable.'
                  : 'Events are generated by a bounded bandpass peak detector; model confidence is unavailable.'}
              </div>
            </div>
          </div>

          <div className="px-4 py-3 border-t flex gap-2" style={{ borderColor: '#E8EEF2' }}>
            <button
              type="button"
              onClick={() => onNavigate('events')}
              className="clinical-btn-secondary flex-1 py-1.5 text-xs cursor-pointer"
            >
              Review events
            </button>
            <button
              type="button"
              onClick={() => onNavigate('reports')}
              className="clinical-btn-primary flex-1 py-1.5 text-xs cursor-pointer"
            >
              View report
            </button>
          </div>
        </div>
      </div>

      {/* Recent / Priority Events Table */}
      <div className="clinical-card overflow-hidden">
        <div
          className="px-4 py-3 border-b flex items-center justify-between gap-2"
          style={{ borderColor: '#E8EEF2' }}
        >
          <div>
            <h3 className="text-sm font-semibold" style={{ color: '#17324D' }}>
              Priority Events for Review
            </h3>
            <p className="text-xs" style={{ color: '#5E6B75' }}>
              Showing {Math.min(10, events.length)} of {events.length} queued strip entries (
              {summary.non_normal_beat_count ?? summary.flagged_event_total ?? 0} non-normal beats,{' '}
              {summary.noise_artifact_count ?? 0} signal-quality/artifact markers, {summary.rhythm_marker_count ?? 0} rhythm markers,{' '}
              {summary.derived_interval_count ?? 0} longest R–R summary)
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('events')}
            className="text-xs font-medium cursor-pointer"
            style={{ color: '#2E6F73' }}
          >
            View all events →
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr
                className="text-xs uppercase tracking-wide border-b"
                style={{ backgroundColor: '#F5F7F8', borderColor: '#D9E1E6', color: '#5E6B75' }}
              >
                <th className="py-2.5 px-4 font-semibold">Time</th>
                <th className="py-2.5 px-4 font-semibold">Event type</th>
                <th className="py-2.5 px-4 font-semibold">Evidence / Confidence</th>
                <th className="py-2.5 px-4 font-semibold">Signal quality</th>
                <th className="py-2.5 px-4 font-semibold">Review status</th>
                <th className="py-2.5 px-4 font-semibold text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {events.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-6 px-4 text-center text-xs" style={{ color: '#5E6B75' }}>
                    No flagged events extracted for this recording.
                  </td>
                </tr>
              ) : (
                events.slice(0, 10).map((ev) => (
                  <tr
                    key={ev.id}
                    className="border-b last:border-b-0 hover:bg-[#FAFBFB]"
                    style={{ borderColor: '#E8EEF2' }}
                  >
                    <td className="py-2.5 px-4 tabular-nums whitespace-nowrap">
                      <div className="font-medium" style={{ color: '#17324D' }}>
                        {formatSecondsToClock(ev.time_seconds)}
                      </div>
                      <div className="text-[11px]" style={{ color: '#5E6B75' }}>
                        {ev.time_seconds} s
                      </div>
                    </td>
                    <td className="py-2.5 px-4">
                      <div className="font-medium" style={{ color: '#263238' }}>
                        {ev.label}
                      </div>
                      {ev.annotation_symbol && ev.annotation_symbol !== 'RR_MAX' && (
                        <div className="text-[11px]" style={{ color: '#5E6B75' }}>
                          Symbol: {ev.annotation_symbol}
                        </div>
                      )}
                    </td>
                    <td className="py-2.5 px-4 text-xs" style={{ color: '#5E6B75' }}>
                      <div>{humanizeEvidenceSource(ev.evidence_source)}</div>
                      <div>
                        Confidence: {ev.confidence !== null && ev.confidence !== undefined ? ev.confidence : 'Unavailable'}
                      </div>
                    </td>
                    <td className="py-2.5 px-4 text-xs">
                      <StatusBadge status={ev.signal_quality} label={humanizeSignalQuality(ev.signal_quality)} />
                    </td>
                    <td className="py-2.5 px-4 text-xs">
                      <StatusBadge status={ev.review_status} />
                    </td>
                    <td className="py-2.5 px-4 text-right">
                      <button
                        type="button"
                        onClick={() => onSelectEventForReview(ev)}
                        className="clinical-btn-secondary px-2.5 py-1 text-xs cursor-pointer"
                      >
                        Open review
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
