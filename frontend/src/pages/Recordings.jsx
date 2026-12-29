import { useState } from 'react'
import { AlertCircle, CheckCircle2, Circle, Upload } from 'lucide-react'
import StatusBadge from '../components/StatusBadge'
import { UI_STRINGS, formatDurationLabel, humanizeEvidenceSource, tr } from '../data/i18n'

const PROCESSING_STEPS = [
  'File selected',
  'Signal loaded',
  'Signal quality checked',
  'Events extracted or annotations read',
  'Report data prepared',
]

export default function Recordings({
  language,
  role = 'technician',
  recordings,
  activeRecordingId,
  processing,
  allowUpload = true,
  onOpenRecording,
  onSelectAndProcess,
  onUpload,
}) {
  const t = UI_STRINGS[language] || UI_STRINGS.en
  const [selectedFiles, setSelectedFiles] = useState([])
  const [samplingRate, setSamplingRate] = useState('360')
  const [datasetLabel, setDatasetLabel] = useState('Uploaded public de-identified ECG')
  const [uploadError, setUploadError] = useState('')
  const [uploading, setUploading] = useState(false)
  const [stepIndex, setStepIndex] = useState(activeRecordingId ? 5 : 0)

  const handleOpenReadOnly = async (recordingId) => {
    setUploadError('')
    try {
      await onOpenRecording(recordingId)
    } catch (err) {
      setUploadError(err.message || 'Failed to process selected recording.')
    }
  }

  const handleSelectClick = async (recordingId) => {
    setUploadError('')
    setStepIndex(1)
    try {
      await onSelectAndProcess(recordingId)
      setStepIndex(5)
    } catch (err) {
      setUploadError(err.message || 'Failed to process selected recording.')
      setStepIndex(0)
    }
  }

  const handleUploadSubmit = async (e) => {
    e.preventDefault()
    setUploadError('')
    if (selectedFiles.length === 0) {
      setUploadError('Select a .csv file or WFDB .hea and .dat files before uploading.')
      return
    }
    const fsNum = Number(samplingRate)
    if (!Number.isFinite(fsNum) || fsNum <= 0 || fsNum > 5000) {
      setUploadError('Sampling frequency must be between 1 and 5000 Hz.')
      return
    }
    setUploading(true)
    setStepIndex(2)
    try {
      await onUpload(selectedFiles, fsNum, datasetLabel)
      setStepIndex(5)
      setSelectedFiles([])
      const input = document.getElementById('ecg-file-upload')
      if (input) input.value = ''
    } catch (err) {
      setUploadError(err.message || 'Upload failed. Check file format and sampling frequency.')
      setStepIndex(0)
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className={`text-xl font-semibold ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#17324D' }}>
          {t.recordingsTitle}
        </h1>
        <p className={`text-sm mt-0.5 ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#5E6B75' }}>
          {t.recordingsSubtitle}
        </p>
      </div>

      {/* Processing step indicator */}
      <div className="clinical-card p-4">
        <div className="text-xs font-semibold uppercase tracking-wide mb-3" style={{ color: '#5E6B75' }}>
          {tr('Processing Pipeline Status')}
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-5 gap-2.5">
          {PROCESSING_STEPS.map((label, idx) => {
            const done = stepIndex > idx || (!processing && !uploading && activeRecordingId && stepIndex === 5)
            const active = (processing || uploading) && idx === Math.min(stepIndex, 4)
            return (
              <div
                key={label}
                className="flex items-center gap-2 px-3 py-2 rounded border text-xs"
                style={{
                  backgroundColor: done ? '#EEF6F2' : active ? '#EAF2F7' : '#F5F7F8',
                  borderColor: done ? '#BDD8C9' : active ? '#C6D8E4' : '#E8EEF2',
                  color: done ? '#285C43' : active ? '#17324D' : '#5E6B75',
                }}
              >
                {done ? (
                  <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                ) : (
                  <Circle className="w-3.5 h-3.5 shrink-0" />
                )}
                <span className="font-medium leading-tight">{tr(label)}</span>
              </div>
            )
          })}
        </div>
      </div>

      {uploadError && (
        <div
          className="px-4 py-3 rounded border flex items-start gap-2.5 text-sm"
          style={{ backgroundColor: '#FAEEEE', borderColor: '#E4BDBD', color: '#8C2F2F' }}
          role="alert"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <div>
            <strong>{tr('Input error:')} </strong>
            {tr(uploadError)}
          </div>
        </div>
      )}

      {/* Upload public ECG panel */}
      <div className="clinical-card p-5">
        <div className="flex flex-wrap items-start justify-between gap-2 mb-3">
          <div>
            <h2 className="text-sm font-semibold" style={{ color: '#17324D' }}>
              {tr('Upload Public ECG File')}
            </h2>
            <p className="text-xs mt-0.5" style={{ color: '#5E6B75' }}>
              {tr('Upload a public, de-identified ECG recording for research analysis. Do not upload private patient information.')}
            </p>
          </div>
          <span
            className="text-[11px] font-medium px-2 py-0.5 rounded border"
            style={{ backgroundColor: '#EAF2F7', borderColor: '#C6D8E4', color: '#17324D' }}
          >
            {tr('Supported: .csv or WFDB (.hea + .dat, optional .atr)')}
          </span>
        </div>

        {!allowUpload ? (
          <div
            className="px-3.5 py-2.5 rounded border text-xs"
            style={{ backgroundColor: '#F5F7F8', borderColor: '#D9E1E6', color: '#5E6B75' }}
          >
            {tr('Uploads work in the local version only. Select any bundled public MIT-BIH record below to inspect and generate reports.')}
          </div>
        ) : (
        <form onSubmit={handleUploadSubmit} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-5">
            <label htmlFor="ecg-file-upload" className="block text-xs font-medium mb-1" style={{ color: '#263238' }}>
              {tr('ECG file(s)')}
            </label>
            {/* The browser's own file button cannot be translated, so it is hidden behind this one. */}
            <label className="clinical-input w-full px-3 py-1.5 text-xs flex items-center gap-2 cursor-pointer">
              <input
                id="ecg-file-upload"
                type="file"
                multiple
                accept=".csv,.hea,.dat,.atr"
                onChange={(e) => setSelectedFiles(Array.from(e.target.files || []))}
                className="sr-only"
              />
              <span className="font-semibold shrink-0" style={{ color: '#2E6F73' }}>
                {tr('Choose files')}
              </span>
              <span className="truncate">
                {selectedFiles.length ? selectedFiles.map((file) => file.name).join(', ') : tr('No file chosen')}
              </span>
            </label>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="ecg-fs" className="block text-xs font-medium mb-1" style={{ color: '#263238' }}>
              {tr('Sampling rate (Hz)')}
            </label>
            <input
              id="ecg-fs"
              type="number"
              min="1"
              max="5000"
              step="1"
              value={samplingRate}
              onChange={(e) => setSamplingRate(e.target.value)}
              className="clinical-input w-full px-3 py-1.5 text-xs tabular-nums"
            />
            <span className="text-[10px]" style={{ color: '#5E6B75' }}>
              {tr('Used for CSV uploads')}
            </span>
          </div>

          <div className="md:col-span-3">
            <label htmlFor="ecg-dataset" className="block text-xs font-medium mb-1" style={{ color: '#263238' }}>
              {tr('Dataset label')}
            </label>
            <input
              id="ecg-dataset"
              type="text"
              value={datasetLabel}
              onChange={(e) => setDatasetLabel(e.target.value)}
              className="clinical-input w-full px-3 py-1.5 text-xs"
            />
          </div>

          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={uploading || processing}
              className="clinical-btn-primary w-full px-3 py-2 text-xs inline-flex items-center justify-center gap-1.5 cursor-pointer"
            >
              <Upload className="w-3.5 h-3.5" />
              {uploading ? tr('Processing…') : tr('Upload & process')}
            </button>
          </div>
        </form>
        )}
      </div>

      {/* Bundled & Uploaded Records Table */}
      <div className="clinical-card overflow-hidden">
        <div className="px-4 py-3 border-b" style={{ borderColor: '#E8EEF2' }}>
          <h2 className="text-sm font-semibold" style={{ color: '#17324D' }}>
            {tr('Available Public Recordings')}
          </h2>
          <p className="text-xs mt-0.5" style={{ color: '#5E6B75' }}>
            {tr('MIT-BIH records are ~30-minute public demonstration recordings (not 24-hour Holter traces).')}
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr
                className="text-[11px] uppercase tracking-wide border-b"
                style={{ backgroundColor: '#F5F7F8', borderColor: '#D9E1E6', color: '#5E6B75' }}
              >
                <th className="py-2.5 px-3 font-semibold">{tr('Recording')}</th>
                <th className="py-2.5 px-3 font-semibold">{tr('Dataset & details')}</th>
                <th className="py-2.5 px-3 font-semibold">{tr('Specs & source')}</th>
                <th className="py-2.5 px-3 font-semibold">{tr('Status')}</th>
                <th className="py-2.5 px-3 font-semibold text-right">{tr('Action')}</th>
              </tr>
            </thead>
            <tbody>
              {recordings.map((rec) => {
                const isActive = rec.recording_id === activeRecordingId
                const isProcessed = rec.processing_status === 'processed'
                const lockedByApproval = role === 'technician' && rec.report_status === 'approved'
                const handoverStatus =
                  rec.report_status === 'approved'
                    ? 'approved'
                    : rec.sent_at
                      ? 'waiting_cardiologist'
                      : 'with_technician'
                return (
                  <tr
                    key={rec.recording_id}
                    className="border-b last:border-b-0"
                    style={{
                      borderColor: '#E8EEF2',
                      backgroundColor: isActive ? '#F7FAFC' : '#FFFFFF',
                    }}
                  >
                    <td className="py-2.5 px-3 tabular-nums whitespace-nowrap align-top">
                      <div className="font-semibold text-xs" style={{ color: '#17324D' }}>
                        {rec.recording_id}
                      </div>
                      {isActive && (
                        <div className="text-[11px] font-medium" style={{ color: '#2E6F73' }}>
                          {tr('Active')}
                        </div>
                      )}
                    </td>
                    <td className="py-2.5 px-3 align-top">
                      <div className="font-medium text-xs" style={{ color: '#263238' }}>
                        {rec.dataset}
                      </div>
                      <div className="text-[11px] leading-snug" style={{ color: '#5E6B75' }}>
                        {tr(rec.description)}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 text-xs tabular-nums align-top whitespace-nowrap" style={{ color: '#5E6B75' }}>
                      <div style={{ color: '#263238' }}>
                        {rec.sampling_frequency_hz ? `${rec.sampling_frequency_hz} Hz` : '360 Hz'} ·{' '}
                        {rec.channel_count ? tr('{count} ch', { count: rec.channel_count }) : '—'} ·{' '}
                        {rec.duration_seconds ? formatDurationLabel(rec.duration_seconds) : '—'}
                      </div>
                      <div className="text-[11px]">{humanizeEvidenceSource(rec.evidence_source)}</div>
                    </td>
                    <td className="py-2.5 px-3 text-xs align-top">
                      <div className="flex flex-col items-start gap-1">
                        <StatusBadge status={rec.processing_status} />
                        {isProcessed && <StatusBadge status={handoverStatus} />}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 text-right whitespace-nowrap align-top">
                      {lockedByApproval && isProcessed ? (
                        <div className="flex flex-col items-end gap-1">
                          {isActive ? (
                            <button
                              type="button"
                              disabled
                              title={tr('Report approved. Only the cardiologist can change this recording.')}
                              className="clinical-btn-secondary px-2.5 py-1.5 text-xs"
                            >
                              {tr('Reprocess')}
                            </button>
                          ) : (
                            <button
                              type="button"
                              disabled={processing || uploading}
                              onClick={() => handleOpenReadOnly(rec.recording_id)}
                              className="clinical-btn-secondary px-2.5 py-1.5 text-xs cursor-pointer"
                            >
                              {tr('View record')}
                            </button>
                          )}
                          <span className="text-[10px]" style={{ color: '#5E6B75' }}>
                            {tr('Approved — cardiologist only')}
                          </span>
                        </div>
                      ) : (
                        <button
                          type="button"
                          disabled={processing || uploading}
                          onClick={() => handleSelectClick(rec.recording_id)}
                          className={`${
                            isActive ? 'clinical-btn-secondary' : 'clinical-btn-primary'
                          } px-2.5 py-1.5 text-xs cursor-pointer`}
                        >
                          {isProcessed
                            ? isActive
                              ? tr('Reprocess')
                              : tr('Load record')
                            : tr('Process & open')}
                        </button>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
