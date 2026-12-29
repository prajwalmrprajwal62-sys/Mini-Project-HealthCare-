const API_BASE = '/api'

let currentDemoRole = null

export function setDemoRole(role) {
  currentDemoRole = role || null
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) }
  if (currentDemoRole) {
    headers['X-Demo-Role'] = currentDemoRole
  }
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const payload = await response.json()
      if (payload?.detail) detail = payload.detail
    } catch {
      const text = await response.text()
      if (text) detail = text
    }
    const err = new Error(detail)
    err.status = response.status
    throw err
  }
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return response.json()
  }
  return response
}

export const api = {
  health: () => request('/health'),
  datasets: () => request('/datasets'),
  listRecordings: () => request('/recordings'),
  selectRecording: (recordingId) =>
    request('/recordings/select', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ recording_id: recordingId }),
    }),
  processRecording: (recordingId) =>
    request(`/recordings/${encodeURIComponent(recordingId)}/process`, {
      method: 'POST',
    }),
  uploadRecording: (files, samplingFrequencyHz, datasetLabel) => {
    const form = new FormData()
    files.forEach((f) => form.append('files', f))
    form.append('sampling_frequency_hz', String(samplingFrequencyHz))
    form.append('dataset_label', datasetLabel)
    return request('/recordings/upload', {
      method: 'POST',
      body: form,
    })
  },
  getSummary: (recordingId) =>
    request(`/recordings/${encodeURIComponent(recordingId)}/summary`),
  getWaveform: (recordingId, startS, endS, maxPoints = 1600) =>
    request(
      `/recordings/${encodeURIComponent(recordingId)}/waveform?start_s=${encodeURIComponent(
        startS,
      )}&end_s=${encodeURIComponent(endS)}&max_points=${maxPoints}`,
    ),
  getEvents: (recordingId, offset = 0, limit = null, status = 'all') => {
    const params = new URLSearchParams({ offset: String(offset) })
    if (limit !== null) params.set('limit', String(limit))
    if (status && status !== 'all') params.set('status', status)
    return request(`/recordings/${encodeURIComponent(recordingId)}/events?${params.toString()}`)
  },
  getEventDetail: (eventId) =>
    request(`/events/${encodeURIComponent(eventId)}`),
  reviewEvent: (eventId, reviewStatus, reviewerComment) =>
    request(`/events/${encodeURIComponent(eventId)}/review`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        review_status: reviewStatus,
        reviewer_comment: reviewerComment,
      }),
    }),
  getReport: (recordingId) =>
    request(`/reports/${encodeURIComponent(recordingId)}`),
  generateReport: (recordingId, useLlm = false) =>
    request(`/reports/${encodeURIComponent(recordingId)}/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ use_llm: useLlm, force_regenerate: true }),
    }),
  saveReport: (recordingId, englishText, kannadaText, reviewerComment) =>
    request(`/reports/${encodeURIComponent(recordingId)}/save`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        english_text: englishText,
        kannada_text: kannadaText,
        reviewer_comment: reviewerComment,
      }),
    }),
  validateReport: (recordingId, englishText, kannadaText) =>
    request(`/reports/${encodeURIComponent(recordingId)}/validate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        english_text: englishText,
        kannada_text: kannadaText,
      }),
    }),
  approveReport: (recordingId, reviewerComment) =>
    request(`/reports/${encodeURIComponent(recordingId)}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reviewer_comment: reviewerComment }),
    }),
  sendToCardiologist: (recordingId, reviewerComment) =>
    request(`/reports/${encodeURIComponent(recordingId)}/send`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reviewer_comment: reviewerComment }),
    }),
  requestFurtherReview: (recordingId, reviewerComment, reprocess = false) =>
    request(
      `/reports/${encodeURIComponent(recordingId)}/request-review?reprocess=${reprocess ? 'true' : 'false'}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reviewer_comment: reviewerComment }),
      },
    ),
  reportPdfUrl: (recordingId) =>
    `${API_BASE}/reports/${encodeURIComponent(recordingId)}/pdf`,
  reportHtmlUrl: (recordingId) =>
    `${API_BASE}/reports/${encodeURIComponent(recordingId)}/html`,
}
