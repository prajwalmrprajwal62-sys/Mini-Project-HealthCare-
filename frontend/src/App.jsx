import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertCircle } from 'lucide-react'
import AppShell from './components/AppShell'
import DatasetInformation from './pages/DatasetInformation'
import EventReview from './pages/EventReview'
import Overview from './pages/Overview'
import Recordings from './pages/Recordings'
import Reports from './pages/Reports'
import SystemInformation from './pages/SystemInformation'
import { api, setDemoRole } from './services/api'
import { setUiLanguage, tr } from './data/i18n'
import { createLatestGuard } from './data/playback'

function savedLanguage() {
  try {
    return window.localStorage.getItem('cardio-language') === 'kn' ? 'kn' : 'en'
  } catch {
    return 'en'
  }
}

function savedRole() {
  try {
    return window.localStorage.getItem('cardio-role') === 'cardiologist' ? 'cardiologist' : 'technician'
  } catch {
    return 'technician'
  }
}

export default function App() {
  const [activePage, setActivePage] = useState('overview')
  const [language, setLanguage] = useState(() => {
    const initial = savedLanguage()
    setUiLanguage(initial)
    return initial
  })
  const [role, setRole] = useState(() => {
    const initial = savedRole()
    setDemoRole(initial)
    return initial
  })
  const startWaveformRequest = useRef(createLatestGuard()).current
  const [waveformFailed, setWaveformFailed] = useState(false)
  const [health, setHealth] = useState(null)
  const [datasetsPayload, setDatasetsPayload] = useState(null)
  const [recordings, setRecordings] = useState([])
  const [activeRecordingId, setActiveRecordingId] = useState(null)
  const [summary, setSummary] = useState(null)
  const [waveform, setWaveform] = useState(null)
  const [waveformLoading, setWaveformLoading] = useState(false)
  const [startS, setStartS] = useState(0)
  const [windowS, setWindowS] = useState(15)
  const [selectedEventId, setSelectedEventId] = useState(null)
  const [reportData, setReportData] = useState(null)
  const [reportLoading, setReportLoading] = useState(false)
  const [processing, setProcessing] = useState(false)
  const [globalError, setGlobalError] = useState('')

  const loadWaveform = useCallback(async (recId, sStart, sWindow) => {
    if (!recId) return
    const isLatest = startWaveformRequest()
    setWaveformLoading(true)
    setWaveformFailed(false)
    try {
      const wf = await api.getWaveform(recId, sStart, sStart + sWindow, 1600)
      // A slow reply for an older position must not replace a newer one.
      if (isLatest()) setWaveform(wf)
    } catch (err) {
      if (isLatest()) {
        setWaveformFailed(true)
        setGlobalError(err.message || 'Unable to load ECG waveform.')
      }
    } finally {
      if (isLatest()) setWaveformLoading(false)
    }
  }, [startWaveformRequest])

  useEffect(() => {
    document.documentElement.lang = language
  }, [language])

  const changeLanguage = (next) => {
    setUiLanguage(next)
    setLanguage(next)
    try {
      window.localStorage.setItem('cardio-language', next)
    } catch {
      // Storage can be blocked; the choice then lasts until reload.
    }
  }

  const changeRole = (next) => {
    setDemoRole(next)
    setRole(next)
    setGlobalError('')
    try {
      window.localStorage.setItem('cardio-role', next)
    } catch {
      // Storage can be blocked; the choice then lasts until reload.
    }
  }

  const loadSummaryAndReport = useCallback(async (recId) => {
    if (!recId) return
    setReportLoading(true)
    try {
      const [sumRes, repRes, recsRes] = await Promise.all([
        api.getSummary(recId),
        api.getReport(recId),
        api.listRecordings(),
      ])
      setSummary(sumRes)
      setReportData(repRes)
      setRecordings(recsRes.recordings || [])
      if (sumRes.events && sumRes.events.length > 0) {
        setSelectedEventId((prev) =>
          prev && sumRes.events.some((e) => e.id === prev) ? prev : sumRes.events[0].id,
        )
      }
      return sumRes
    } finally {
      setReportLoading(false)
    }
  }, [])

  // Initial bootstrap from FastAPI backend
  useEffect(() => {
    let cancelled = false
    async function init() {
      try {
        const [healthRes, dsRes, recsRes] = await Promise.all([
          api.health(),
          api.datasets(),
          api.listRecordings(),
        ])
        if (cancelled) return
        setHealth(healthRes)
        setDatasetsPayload(dsRes)
        const recs = recsRes.recordings || []
        setRecordings(recs)

        const firstProcessed =
          recs.find((r) => r.recording_id === 'mitdb_100' && r.processing_status === 'processed') ||
          recs.find((r) => r.processing_status === 'processed')
        if (firstProcessed) {
          setActiveRecordingId(firstProcessed.recording_id)
          const sumRes = await loadSummaryAndReport(firstProcessed.recording_id)
          if (sumRes) {
            await loadWaveform(firstProcessed.recording_id, 0, 15)
          }
        }
      } catch (err) {
        if (!cancelled) {
          setGlobalError(
            `Cannot reach CardioReport-Kannada backend API (${err.message}). Confirm FastAPI is running on port 8000.`,
          )
        }
      }
    }
    init()
    return () => {
      cancelled = true
    }
  }, [loadSummaryAndReport, loadWaveform])

  // Refresh waveform whenever window position/size changes
  useEffect(() => {
    if (!activeRecordingId || !summary) return
    loadWaveform(activeRecordingId, startS, windowS)
  }, [activeRecordingId, startS, windowS, summary?.recording_id, loadWaveform])

  const handleOpenRecording = async (recordingId) => {
    setGlobalError('')
    await api.selectRecording(recordingId)
    setActiveRecordingId(recordingId)
    setStartS(0)
    const sumRes = await loadSummaryAndReport(recordingId)
    setSelectedEventId(sumRes?.events?.[0]?.id || null)
    await loadWaveform(recordingId, 0, windowS)
    setActivePage('overview')
  }

  const handleSelectAndProcess = async (recordingId) => {
    setGlobalError('')
    setProcessing(true)
    try {
      await api.selectRecording(recordingId)
      const res = await api.processRecording(recordingId)
      setActiveRecordingId(recordingId)
      setStartS(0)
      setSelectedEventId(res.summary?.events?.[0]?.id || null)
      await loadSummaryAndReport(recordingId)
      await loadWaveform(recordingId, 0, windowS)
      setActivePage('overview')
    } finally {
      setProcessing(false)
    }
  }

  const handleUpload = async (files, samplingFrequencyHz, datasetLabel) => {
    setGlobalError('')
    setProcessing(true)
    try {
      const res = await api.uploadRecording(files, samplingFrequencyHz, datasetLabel)
      const newId = res.recording_id
      setActiveRecordingId(newId)
      setStartS(0)
      setSelectedEventId(res.summary?.events?.[0]?.id || null)
      await loadSummaryAndReport(newId)
      await loadWaveform(newId, 0, windowS)
      setActivePage('overview')
    } finally {
      setProcessing(false)
    }
  }

  const handleSelectEventForReview = (ev) => {
    setSelectedEventId(ev.id)
    const targetStart = Math.max(0, Math.floor(ev.time_seconds - windowS / 2))
    setStartS(targetStart)
    setActivePage('events')
  }

  const handleSelectMarker = (eventId) => {
    setSelectedEventId(eventId)
  }

  const handleSaveEventReview = async (eventId, reviewStatus, reviewerComment) => {
    await api.reviewEvent(eventId, reviewStatus, reviewerComment)
    if (activeRecordingId) {
      await loadSummaryAndReport(activeRecordingId)
    }
  }

  const refreshReport = async () => {
    if (!activeRecordingId) return
    await loadSummaryAndReport(activeRecordingId)
  }

  return (
    <AppShell
      activePage={activePage}
      onNavigate={setActivePage}
      language={language}
      onLanguageChange={changeLanguage}
      role={role}
      onRoleChange={changeRole}
      recordingId={activeRecordingId}
      reportStatus={reportData?.report?.report_status || summary?.report_status || 'pending_review'}
    >
      {globalError && (
        <div
          className="mb-4 px-4 py-3 rounded border flex items-start gap-2.5 text-xs"
          style={{ backgroundColor: '#FAEEEE', borderColor: '#E4BDBD', color: '#8C2F2F' }}
          role="alert"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="flex-1">{tr(globalError)}</div>
          <button
            type="button"
            onClick={() => setGlobalError('')}
            className="font-semibold cursor-pointer"
          >
            {tr('Dismiss')}
          </button>
        </div>
      )}

      {activePage === 'overview' && (
        <Overview
          language={language}
          summary={summary}
          waveform={waveform}
          waveformLoading={waveformLoading}
          waveformFailed={waveformFailed}
          startS={startS}
          windowS={windowS}
          selectedEventId={selectedEventId}
          events={summary?.events || []}
          onChangeStart={setStartS}
          onChangeWindow={(nextWin) => {
            setWindowS(nextWin)
            if (summary && startS + nextWin > summary.duration_seconds) {
              setStartS(Math.max(0, summary.duration_seconds - nextWin))
            }
          }}
          onSelectEventForReview={handleSelectEventForReview}
          onSelectMarker={handleSelectMarker}
          onNavigate={setActivePage}
        />
      )}

      {activePage === 'recordings' && (
        <Recordings
          language={language}
          role={role}
          recordings={recordings}
          activeRecordingId={activeRecordingId}
          processing={processing}
          allowUpload={health?.allow_upload !== false}
          onOpenRecording={handleOpenRecording}
          onSelectAndProcess={handleSelectAndProcess}
          onUpload={handleUpload}
        />
      )}

      {activePage === 'events' && (
        <EventReview
          language={language}
          role={role}
          summary={summary}
          events={summary?.events || []}
          selectedEventId={selectedEventId}
          onSelectEvent={setSelectedEventId}
          onSaveEventReview={handleSaveEventReview}
        />
      )}

      {activePage === 'reports' && (
        <Reports
          language={language}
          role={role}
          recordingId={activeRecordingId}
          reportData={reportData}
          loading={reportLoading}
          onRefresh={refreshReport}
          onStatusChange={refreshReport}
        />
      )}

      {activePage === 'datasets' && (
        <DatasetInformation language={language} datasetsPayload={datasetsPayload} />
      )}

      {activePage === 'system' && (
        <SystemInformation language={language} health={health} datasetsPayload={datasetsPayload} />
      )}
    </AppShell>
  )
}
