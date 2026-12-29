import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Pause, Play, SkipForward, ZoomIn, ZoomOut } from 'lucide-react'
import { formatSecondsToClock, tr } from '../data/i18n'
import { maxStartFor, nextFlag, nextPlaybackStart } from '../data/playback'

const WINDOW_OPTIONS = [5, 10, 15, 30]
const TICK_MS = 1000

export default function ECGWaveform({
  waveform,
  loading,
  failed,
  startS,
  windowS,
  durationS,
  selectedEventId,
  events = [],
  onChangeStart,
  onChangeWindow,
  onSelectMarker,
}) {
  const [playing, setPlaying] = useState(false)
  const lastTick = useRef(0)
  const heldRange = useRef(null)
  const width = 920
  const height = 250
  const padL = 48
  const padR = 16
  const padT = 18
  const padB = 30
  const innerW = width - padL - padR
  const innerH = height - padT - padB

  const points = waveform?.points || []
  const markers = waveform?.markers || []
  const endS = Math.min(durationS || windowS, startS + windowS)

  let yMin = -1.2
  let yMax = 1.6
  if (points.length > 0) {
    let minVal = Infinity
    let maxVal = -Infinity
    for (const p of points) {
      if (p.v < minVal) minVal = p.v
      if (p.v > maxVal) maxVal = p.v
    }
    const span = Math.max(0.4, maxVal - minVal)
    yMin = minVal - span * 0.14
    yMax = maxVal + span * 0.14
  }

  // While playing, the vertical scale only widens, so the trace does not jump every second.
  if (!playing) {
    heldRange.current = null
  } else if (points.length > 0) {
    if (heldRange.current) {
      yMin = Math.min(heldRange.current.yMin, yMin)
      yMax = Math.max(heldRange.current.yMax, yMax)
    }
    heldRange.current = { yMin, yMax }
  }

  const t0 = waveform?.start_seconds ?? startS
  const t1 = waveform?.end_seconds ?? endS
  const tSpan = Math.max(0.5, t1 - t0)
  const ySpan = Math.max(0.1, yMax - yMin)

  const xOf = (t) => padL + ((t - t0) / tSpan) * innerW
  const yOf = (v) => padT + innerH - ((v - yMin) / ySpan) * innerH

  let pathD = ''
  for (let i = 0; i < points.length; i++) {
    const p = points[i]
    const x = xOf(p.t).toFixed(1)
    const y = yOf(p.v).toFixed(1)
    pathD += i === 0 ? `M ${x} ${y}` : ` L ${x} ${y}`
  }

  // Calm grid tick steps
  const majorStep = tSpan <= 6 ? 1 : tSpan <= 16 ? 2 : 5
  const firstTick = Math.ceil(t0 / majorStep) * majorStep
  const xTicks = []
  for (let t = firstTick; t <= t1 + 0.001; t += majorStep) {
    xTicks.push(Number(t.toFixed(2)))
  }

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((frac) => yMin + frac * ySpan)
  const maxStart = maxStartFor(durationS, windowS)
  const canPlay = points.length > 0 && maxStart > 0 && startS < maxStart

  // One step per second. The next step is scheduled only after the previous request
  // has finished, so requests never pile up on a slow connection.
  useEffect(() => {
    if (!playing || loading) return undefined
    if (startS >= maxStart) {
      setPlaying(false)
      return undefined
    }
    const wait = Math.max(0, TICK_MS - (Date.now() - lastTick.current))
    const timer = setTimeout(() => {
      lastTick.current = Date.now()
      onChangeStart(nextPlaybackStart(startS, maxStart))
    }, wait)
    return () => clearTimeout(timer)
  }, [playing, loading, startS, maxStart, onChangeStart])

  useEffect(() => {
    if (failed) setPlaying(false)
  }, [failed])

  const togglePlay = () => {
    lastTick.current = Date.now()
    setPlaying((value) => !value)
  }

  // Moving the view by hand always pauses playback.
  const pause = () => setPlaying(false)

  const nextEvent = nextFlag(events, startS, windowS, maxStart)

  const jumpToNext = () => {
    if (!nextEvent) return
    pause()
    onChangeStart(nextEvent.start)
    onSelectMarker?.(nextEvent.event.id)
  }

  let playHint = ''
  if (points.length === 0) playHint = tr('No waveform loaded for this recording.')
  else if (maxStart <= 0) playHint = tr('This recording is too short to play.')
  else if (startS >= maxStart) playHint = tr('End of recording. Move back to play again.')

  const handleStep = (dir) => {
    pause()
    const step = Math.max(2, Math.round(windowS * 0.6))
    const next = Math.max(0, Math.min(maxStart, startS + dir * step))
    onChangeStart(next)
  }

  const handleZoom = (dir) => {
    pause()
    const idx = WINDOW_OPTIONS.indexOf(windowS)
    if (idx === -1) {
      onChangeWindow(10)
      return
    }
    const nextIdx = Math.max(0, Math.min(WINDOW_OPTIONS.length - 1, idx + dir))
    onChangeWindow(WINDOW_OPTIONS[nextIdx])
  }

  return (
    <div className="clinical-card">
      <div
        className="px-4 py-3 border-b flex flex-wrap items-center justify-between gap-3"
        style={{ borderColor: '#E8EEF2' }}
      >
        <div>
          <h3 className="text-sm font-semibold" style={{ color: '#17324D' }}>
            {tr('ECG Waveform Overview')}
          </h3>
          <p className="text-xs mt-0.5 tabular-nums" style={{ color: '#5E6B75' }}>
            {tr('Lead:')} {waveform?.lead_name || '—'} {tr('· Window:')} {startS.toFixed(1)}s – {endS.toFixed(1)}s (
            {formatSecondsToClock(startS)} – {formatSecondsToClock(endS)}) ·{' '}
            {waveform?.sampling_frequency_hz || '—'} Hz
          </p>
          <p className="text-[11px] mt-0.5" style={{ color: '#5E6B75' }}>
            {tr('Recorded ECG playback, not live monitoring. Moving it by hand pauses it.')}
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            onClick={togglePlay}
            disabled={!playing && !canPlay}
            className="clinical-btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1.5 cursor-pointer"
            aria-label={playing ? tr('Pause the moving ECG') : tr('Start moving the ECG')}
            title={playing ? tr('Pause the moving ECG') : playHint || tr('Start moving the ECG')}
          >
            {playing ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {playing ? tr('Pause') : tr('Start')}
          </button>
          <button
            type="button"
            onClick={jumpToNext}
            disabled={!nextEvent}
            className="clinical-btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1.5 cursor-pointer"
            title={tr('Jump to the next flagged event')}
          >
            <SkipForward className="w-3.5 h-3.5" />
            {tr('Next flag')}
          </button>
          <div className="flex items-center border rounded overflow-hidden" style={{ borderColor: '#D9E1E6' }}>
            {WINDOW_OPTIONS.map((opt) => (
              <button
                key={opt}
                type="button"
                onClick={() => {
                  pause()
                  onChangeWindow(opt)
                }}
                className="px-2.5 py-1 text-xs font-medium cursor-pointer"
                style={{
                  backgroundColor: windowS === opt ? '#EAF2F7' : '#FFFFFF',
                  color: windowS === opt ? '#17324D' : '#5E6B75',
                  borderRight: opt !== WINDOW_OPTIONS[WINDOW_OPTIONS.length - 1] ? '1px solid #D9E1E6' : 'none',
                }}
              >
                {opt}s
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => handleZoom(-1)}
            className="clinical-btn-secondary p-1.5 cursor-pointer"
            title={tr('Zoom in')}
            disabled={windowS === WINDOW_OPTIONS[0]}
          >
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => handleZoom(1)}
            className="clinical-btn-secondary p-1.5 cursor-pointer"
            title={tr('Zoom out')}
            disabled={windowS === WINDOW_OPTIONS[WINDOW_OPTIONS.length - 1]}
          >
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => handleStep(-1)}
            className="clinical-btn-secondary p-1.5 cursor-pointer"
            title={tr('Previous segment')}
            disabled={startS <= 0}
          >
            <ChevronLeft className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => handleStep(1)}
            className="clinical-btn-secondary p-1.5 cursor-pointer"
            title={tr('Next segment')}
            disabled={startS >= maxStart}
          >
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="px-4 pt-3 pb-2 bg-white">
        {loading && points.length === 0 ? (
          <div className="h-[250px] flex items-center justify-center text-sm" style={{ color: '#5E6B75' }}>
            {tr('Loading ECG waveform…')}
          </div>
        ) : points.length === 0 ? (
          <div className="h-[250px] flex items-center justify-center text-sm" style={{ color: '#5E6B75' }}>
            {tr('No waveform loaded for this recording.')}
          </div>
        ) : (
          <svg
            viewBox={`0 0 ${width} ${height}`}
            className="w-full h-auto block"
            role="img"
            aria-label={tr('ECG waveform plot with event markers')}
          >
            <rect x={padL} y={padT} width={innerW} height={innerH} fill="#FFFFFF" stroke="#D9E1E6" strokeWidth="1" />

            {/* Subtle horizontal grid */}
            {yTicks.map((val, idx) => {
              const y = yOf(val)
              return (
                <g key={`y-${idx}`}>
                  <line x1={padL} x2={width - padR} y1={y} y2={y} stroke="#EEF2F5" strokeWidth="1" />
                  <text
                    x={padL - 8}
                    y={y + 3}
                    textAnchor="end"
                    fontSize="10"
                    fill="#5E6B75"
                  >
                    {val.toFixed(1)}
                  </text>
                </g>
              )
            })}

            {/* Subtle vertical time grid */}
            {xTicks.map((t) => {
              const x = xOf(t)
              return (
                <g key={`x-${t}`}>
                  <line x1={x} x2={x} y1={padT} y2={padT + innerH} stroke="#E4ECEF" strokeWidth="1" />
                  <text
                    x={x}
                    y={height - 10}
                    textAnchor="middle"
                    fontSize="10"
                    fill="#5E6B75"
                  >
                    {t.toFixed(0)}s
                  </text>
                </g>
              )
            })}

            {/* Event markers */}
            {markers.map((m) => {
              const mx = xOf(m.time_seconds)
              const isSelected = m.id === selectedEventId
              const isWarn = m.type === 'noisy_segment' || m.type === 'long_rr_interval' || m.type === 'unknown_annotation'
              const color = isWarn ? '#B7791F' : '#B54747'
              return (
                <g
                  key={m.id}
                  onClick={() => {
                    pause()
                    onSelectMarker?.(m.id)
                  }}
                  style={{ cursor: 'pointer' }}
                >
                  {isSelected && (
                    <rect
                      x={Math.max(padL, mx - 14)}
                      y={padT}
                      width={28}
                      height={innerH}
                      fill={color}
                      opacity="0.09"
                    />
                  )}
                  <line
                    x1={mx}
                    x2={mx}
                    y1={padT}
                    y2={padT + innerH}
                    stroke={color}
                    strokeWidth={isSelected ? 1.8 : 1.1}
                    strokeDasharray={isSelected ? undefined : '3 3'}
                  />
                  <circle cx={mx} cy={padT + 8} r={isSelected ? 4.5 : 3.5} fill={color}>
                    <title>{`${tr(m.label)} (${m.time_seconds}s)`}</title>
                  </circle>
                </g>
              )
            })}

            {/* ECG waveform trace */}
            <path
              d={pathD}
              fill="none"
              stroke="#17324D"
              strokeWidth="1.35"
              strokeLinejoin="round"
              strokeLinecap="round"
            />

            {/* Axis labels */}
            <text
              x={14}
              y={padT + innerH / 2}
              transform={`rotate(-90 14 ${padT + innerH / 2})`}
              textAnchor="middle"
              fontSize="10"
              fill="#5E6B75"
            >
              {tr('Amplitude (')}{waveform?.units || 'mV'})
            </text>
          </svg>
        )}

        {/* Scrub bar + legend */}
        <div className="mt-2 pt-2 border-t flex flex-wrap items-center justify-between gap-3 text-xs" style={{ borderColor: '#EEF2F5', color: '#5E6B75' }}>
          <div className="flex items-center gap-3 flex-1 min-w-[220px]">
            <span className="shrink-0 tabular-nums">00:00</span>
            <input
              type="range"
              min={0}
              max={maxStart}
              step={1}
              value={Math.min(startS, maxStart)}
              onChange={(e) => {
                pause()
                onChangeStart(Number(e.target.value))
              }}
              className="flex-1 accent-[#2E6F73] cursor-pointer"
              aria-label={tr('Waveform time position')}
              disabled={maxStart <= 0}
            />
            <span className="shrink-0 tabular-nums">{formatSecondsToClock(durationS)}</span>
          </div>
          <div className="flex items-center gap-4 shrink-0">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-0.5 inline-block" style={{ backgroundColor: '#17324D' }} />
              {tr('ECG trace')}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full inline-block" style={{ backgroundColor: '#B54747' }} />
              {tr('Beat / rhythm flag')}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full inline-block" style={{ backgroundColor: '#B7791F' }} />
              {tr('Noise / long R–R')}
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
