import { KN_PATTERNS, KN_TEXT } from './kn'

let uiLanguage = 'en'
export function setUiLanguage(language) {
  uiLanguage = language
}

// Translate a string shown on screen. Unknown strings are returned unchanged.
export function tr(text, vars) {
  if (text === null || text === undefined) return text
  let out = String(text)
  if (uiLanguage === 'kn') {
    if (Object.prototype.hasOwnProperty.call(KN_TEXT, out)) out = KN_TEXT[out]
    else {
      const hit = KN_PATTERNS.find(([pattern]) => pattern.test(out))
      if (hit) out = out.replace(hit[0], hit[1])
    }
  }
  if (vars) out = out.replace(/\{(\w+)\}/g, (match, key) => (key in vars ? String(vars[key]) : match))
  return out
}

export const UI_STRINGS = {
  en: {
    appName: 'CardioReport-Kannada',
    projectTag: 'AI-Holter Research Prototype',
    reviewerRole: 'Research Reviewer',
    safetyBanner:
      'Research prototype only. Not a medical device. Results require qualified clinical review.',
    navSectionMain: 'Clinical Workspace',
    navSectionRef: 'Reference',
    nav: {
      overview: 'Overview',
      recordings: 'ECG Recordings',
      events: 'Event Review',
      reports: 'Reports',
      datasets: 'Dataset Information',
      system: 'System Information',
    },
    overviewTitle: 'ECG Review Overview',
    overviewSubtitle: 'Review public ECG recordings and prepare bilingual draft reports.',
    recordingsTitle: 'ECG Recordings',
    recordingsSubtitle: 'Select a bundled public MIT-BIH record or upload a de-identified ECG file.',
    eventsTitle: 'Event Review',
    eventsSubtitle: 'Inspect supporting ECG strips, review flagged annotations, and record notes.',
    reportsTitle: 'Draft ECG Report',
    reportsSubtitle: 'Structured bilingual English–Kannada research draft linked to verified measurements.',
    datasetsTitle: 'Dataset Information',
    datasetsSubtitle: 'Provenance and scope of public de-identified ECG datasets used in this prototype.',
    systemTitle: 'System Information',
    systemSubtitle: 'Architecture, pipeline versions, validation method, and documented limitations.',
    sidebarFooter: 'Public research data only. Final interpretation requires a qualified cardiologist.',
  },
  kn: {
    appName: 'CardioReport-Kannada',
    projectTag: 'AI-Holter ಸಂಶೋಧನಾ ಮಾದರಿ',
    reviewerRole: 'ಸಂಶೋಧನಾ ಪರಿಶೀಲಕರು',
    safetyBanner:
      'ಸಂಶೋಧನಾ ಮಾದರಿ ಮಾತ್ರ. ವೈದ್ಯಕೀಯ ಸಾಧನವಲ್ಲ. ಫಲಿತಾಂಶಗಳಿಗೆ ಅರ್ಹ ಹೃದ್ರೋಗ ತಜ್ಞರ ಪರಿಶೀಲನೆ ಅಗತ್ಯವಿದೆ.',
    navSectionMain: 'ಪರಿಶೀಲನಾ ಕಾರ್ಯಕ್ಷೇತ್ರ',
    navSectionRef: 'ಮಾಹಿತಿ',
    nav: {
      overview: 'ಅವಲೋಕನ',
      recordings: 'ECG ರೆಕಾರ್ಡಿಂಗ್‌ಗಳು',
      events: 'ಘಟನೆ ಪರಿಶೀಲನೆ',
      reports: 'ವರದಿಗಳು',
      datasets: 'ಡೇಟಾಸೆಟ್ ಮಾಹಿತಿ',
      system: 'ವ್ಯವಸ್ಥೆಯ ಮಾಹಿತಿ',
    },
    overviewTitle: 'ECG ಪರಿಶೀಲನಾ ಅವಲೋಕನ',
    overviewSubtitle: 'ಸಾರ್ವಜನಿಕ ECG ರೆಕಾರ್ಡಿಂಗ್‌ಗಳನ್ನು ಪರಿಶೀಲಿಸಿ ದ್ವಿಭಾಷಾ ಕರಡು ವರದಿಗಳನ್ನು ಸಿದ್ಧಪಡಿಸಿ.',
    recordingsTitle: 'ECG ರೆಕಾರ್ಡಿಂಗ್‌ಗಳು',
    recordingsSubtitle: 'ಸಾರ್ವಜನಿಕ MIT-BIH ರೆಕಾರ್ಡ್ ಆಯ್ಕೆಮಾಡಿ ಅಥವಾ ಗುರುತುರಹಿತ ECG ಕಡತ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ.',
    eventsTitle: 'ಘಟನೆ ಪರಿಶೀಲನೆ',
    eventsSubtitle: 'ಪೂರಕ ECG ಪಟ್ಟಿಗಳನ್ನು ವೀಕ್ಷಿಸಿ ಮತ್ತು ಪರಿಶೀಲನಾ ಟಿಪ್ಪಣಿಗಳನ್ನು ದಾಖಲಿಸಿ.',
    reportsTitle: 'ಕರಡು ECG ವರದಿ',
    reportsSubtitle: 'ಪರಿಶೀಲಿಸಿದ ಅಳತೆಗಳಿಗೆ ಜೋಡಿಸಿದ ಇಂಗ್ಲಿಷ್–ಕನ್ನಡ ಕರಡು ವರದಿ.',
    datasetsTitle: 'ಡೇಟಾಸೆಟ್ ಮಾಹಿತಿ',
    datasetsSubtitle: 'ಈ ಮಾದರಿಯಲ್ಲಿ ಬಳಸಿದ ಸಾರ್ವಜನಿಕ ಗುರುತುರಹಿತ ECG ಡೇಟಾಸೆಟ್‌ಗಳ ವಿವರಗಳು.',
    systemTitle: 'ವ್ಯವಸ್ಥೆಯ ಮಾಹಿತಿ',
    systemSubtitle: 'ವಿನ್ಯಾಸ, ಆವೃತ್ತಿಗಳು, ಮೌಲ್ಯಮಾಪನ ವಿಧಾನ ಮತ್ತು ಮಿತಿಗಳು.',
    sidebarFooter: 'ಸಾರ್ವಜನಿಕ ಸಂಶೋಧನಾ ಡೇಟಾ ಮಾತ್ರ. ಅಂತಿಮ ನಿರ್ಣಯಕ್ಕೆ ಹೃದ್ರೋಗ ತಜ್ಞರ ಪರಿಶೀಲನೆ ಅಗತ್ಯ.',
  },
}

export function formatSecondsToClock(seconds) {
  if (seconds === null || seconds === undefined || Number.isNaN(Number(seconds))) return '—'
  const total = Math.max(0, Math.round(Number(seconds)))
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  if (h > 0) {
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  }
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

export function formatDurationLabel(seconds) {
  if (seconds === null || seconds === undefined || Number.isNaN(Number(seconds))) return '—'
  const s = Number(seconds)
  if (s >= 60) {
    const mins = (s / 60).toFixed(1)
    return `${mins} min`
  }
  return `${s.toFixed(1)} s`
}

export function humanizeEvidenceSource(source) {
  if (source === 'public_annotation') return tr('Public annotation')
  if (source === 'signal_peak_detector') return tr('Peak detector (v0)')
  return source || tr('Not available')
}

export function humanizeSignalQuality(val) {
  if (val === 'good') return tr('Good (heuristic)')
  if (val === 'review_noise') return tr('Flagged noisy')
  if (val === 'not_calculated') return tr('Not calculated')
  return val || tr('Not available')
}
