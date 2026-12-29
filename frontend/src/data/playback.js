// Pure rules behind the ECG Start/Pause and Next flag buttons (tested in scripts/checks.test.mjs).

export const maxStartFor = (durationS, windowS) => Math.max(0, (durationS || 0) - windowS)

// One playback tick: move one second forward, never past the last full window.
export const nextPlaybackStart = (startS, maxStart) => Math.min(maxStart, startS + 1)

// The nearest flagged event whose centred window lies ahead of the current view.
export function nextFlag(events, startS, windowS, maxStart) {
  return events
    .map((event) => ({ event, start: Math.max(0, Math.min(maxStart, event.time_seconds - windowS / 2)) }))
    .filter((item) => item.start > startS + 0.5)
    .sort((a, b) => a.start - b.start)[0]
}

// Each call starts a new request and returns a check that is true only while it is the newest.
export function createLatestGuard() {
  let latest = 0
  return () => {
    const id = ++latest
    return () => id === latest
  }
}
