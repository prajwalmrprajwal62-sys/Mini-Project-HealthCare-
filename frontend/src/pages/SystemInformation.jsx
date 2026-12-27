import { ArrowRight } from 'lucide-react'
import { UI_STRINGS } from '../data/i18n'

const PIPELINE_NODES = [
  'Public ECG input',
  'Preprocessing',
  'Event extraction',
  'Verified JSON',
  'Bilingual draft',
  'Numeric validator',
  'Reviewer approval',
  'PDF record',
]

const LIMITATIONS = [
  'Public de-identified research datasets only (MIT-BIH demonstration records are ~30 minutes, not 24-hour Holter recordings).',
  'Not clinically validated and not a certified medical device.',
  'Must not be used for independent diagnosis, triage, or treatment decisions.',
  'Results on public Western datasets may not generalise to Indian patient populations or wearable patch hardware.',
  'Annotation-based events do not carry model confidence scores; heuristic signal quality is not a validated index.',
  'Flagged intervals (such as longest detected R–R) may reflect missed beats or artifacts and require ECG strip inspection.',
  'Kannada report wording is a deterministic starter template requiring verification by a native Kannada-speaking clinician.',
  'Any future use of SJICSR / hospital patient data requires ethics committee approval and institutional governance.',
]

export default function SystemInformation({ language, health, datasetsPayload }) {
  const t = UI_STRINGS[language] || UI_STRINGS.en
  const sys = datasetsPayload?.system || {}
  const llm = health?.llm || sys?.llm || {}
  const evaluation = datasetsPayload?.evaluation || null
  const ds2 = evaluation?.ds2_totals || null

  return (
    <div className="space-y-5">
      <div>
        <h1 className={`text-xl font-semibold ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#17324D' }}>
          {t.systemTitle}
        </h1>
        <p className={`text-sm mt-0.5 ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#5E6B75' }}>
          {t.systemSubtitle}
        </p>
      </div>

      {/* Pipeline flow */}
      <div className="clinical-card p-5">
        <h2 className="text-sm font-semibold mb-3" style={{ color: '#17324D' }}>
          Processing &amp; Verification Pipeline
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          {PIPELINE_NODES.map((node, idx) => (
            <div key={node} className="flex items-center gap-2">
              <span
                className="px-2.5 py-1.5 rounded border text-xs font-medium"
                style={{ backgroundColor: '#F5F7F8', borderColor: '#D9E1E6', color: '#17324D' }}
              >
                {node}
              </span>
              {idx < PIPELINE_NODES.length - 1 && (
                <ArrowRight className="w-3.5 h-3.5 shrink-0" style={{ color: '#5E6B75' }} />
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Runtime details */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="clinical-card p-5 space-y-2.5 text-sm">
          <h2 className="text-sm font-semibold pb-2 border-b" style={{ color: '#17324D', borderColor: '#E8EEF2' }}>
            Application &amp; Pipeline Metadata
          </h2>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Application version</span>
            <strong>{sys.app_version || health?.version || 'v0.1 research prototype'}</strong>
          </div>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Backend status</span>
            <strong style={{ color: health?.status === 'ok' ? '#285C43' : '#8C2F2F' }}>
              {health?.status === 'ok' ? 'Connected (FastAPI)' : 'Unavailable'}
            </strong>
          </div>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Data storage</span>
            <strong className="text-right">{sys.storage || 'Local SQLite'}</strong>
          </div>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Annotation event source</span>
            <strong className="font-mono text-xs">{sys.event_source_annotation || 'annotation_baseline_v1'}</strong>
          </div>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Unannotated upload fallback</span>
            <strong className="font-mono text-xs">{sys.event_source_fallback || 'bandpass_peak_detector_v0'}</strong>
          </div>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Report generator</span>
            <strong className="font-mono text-xs">{sys.report_generator_version || 'deterministic_v1'}</strong>
          </div>
        </div>

        <div className="clinical-card p-5 space-y-2.5 text-sm">
          <h2 className="text-sm font-semibold pb-2 border-b" style={{ color: '#17324D', borderColor: '#E8EEF2' }}>
            Optional LLM &amp; Safety Guardrails
          </h2>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Optional LLM enabled</span>
            <strong className="text-right">{llm.llm_enabled ? 'Yes' : 'No (deterministic default)'}</strong>
          </div>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Configured provider</span>
            <strong>{llm.provider || 'ollama'}</strong>
          </div>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Target model</span>
            <strong className="font-mono text-xs">{llm.model || 'qwen2.5:3b'}</strong>
          </div>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Deterministic fallback</span>
            <strong>Always active</strong>
          </div>
          <div className="flex justify-between items-baseline gap-3 flex-wrap">
            <span style={{ color: '#5E6B75' }}>Review policy</span>
            <strong>Human approval required</strong>
          </div>
          <p className="text-xs pt-2 border-t" style={{ borderColor: '#EEF2F5', color: '#5E6B75' }}>
            When enabled, only verified scalar JSON values enter the LLM prompt (raw waveforms never leave the analysis
            module). Every number and safety notice is verified in Python before acceptance.
          </p>
        </div>
      </div>

      {/* Timing-rule Evaluation (DS2 totals from outputs/eval.json) */}
      {ds2 && (
        <div className="clinical-card overflow-hidden">
          <div className="px-5 py-3.5 border-b flex flex-wrap items-baseline justify-between gap-2" style={{ borderColor: '#E8EEF2' }}>
            <h2 className="text-sm font-semibold" style={{ color: '#17324D' }}>
              MIT-BIH DS2 Timing-Rule Evaluation
            </h2>
            <span className="text-xs tabular-nums" style={{ color: '#5E6B75' }}>
              Threshold T = {Number(evaluation.chosen_threshold_T).toFixed(2)} (selected by best F1 on DS1 only; 22 test records, paced records excluded)
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse tabular-nums">
              <thead>
                <tr style={{ backgroundColor: '#F5F7F8', color: '#5E6B75' }}>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>TP</th>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>FP</th>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>FN</th>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>TN</th>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>Sensitivity</th>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>Specificity</th>
                  <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>PPV</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td className="py-2.5 px-4 font-semibold" style={{ color: '#17324D' }}>{ds2.tp}</td>
                  <td className="py-2.5 px-4">{ds2.fp}</td>
                  <td className="py-2.5 px-4">{ds2.fn}</td>
                  <td className="py-2.5 px-4">{ds2.tn}</td>
                  <td className="py-2.5 px-4 font-semibold" style={{ color: '#17324D' }}>
                    {(Number(ds2.sensitivity) * 100).toFixed(2)}%
                  </td>
                  <td className="py-2.5 px-4 font-semibold" style={{ color: '#17324D' }}>
                    {(Number(ds2.specificity) * 100).toFixed(2)}%
                  </td>
                  <td className="py-2.5 px-4 font-semibold" style={{ color: '#17324D' }}>
                    {(Number(ds2.ppv) * 100).toFixed(2)}%
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div className="px-5 py-2.5 border-t text-xs" style={{ borderColor: '#EEF2F5', color: '#5E6B75', backgroundColor: '#FAFBFB' }}>
            Tests a timing rule on annotated beat positions. It does not test beat detection and is not a diagnosis.
          </div>
        </div>
      )}

      {/* Limitations */}
      <div className="clinical-card p-5">
        <h2 className="text-sm font-semibold mb-3" style={{ color: '#17324D' }}>
          Limitations
        </h2>
        <ul className="space-y-2 text-xs leading-relaxed list-disc pl-5" style={{ color: '#263238' }}>
          {LIMITATIONS.map((item, idx) => (
            <li key={idx}>{item}</li>
          ))}
        </ul>
      </div>

      {/* Project Context & Future Work */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="clinical-card p-5 space-y-2 text-xs" style={{ color: '#263238' }}>
          <h2 className="text-sm font-semibold" style={{ color: '#17324D' }}>
            Academic Project Context
          </h2>
          <p style={{ color: '#5E6B75' }}>
            CSBS V Semester Mini-Project — Topic 5: LLM-Assisted Bilingual ECG Report, Department of Computer Science
            and Business Systems, Dr. Ambedkar Institute of Technology, Bengaluru.
          </p>
          <ul className="list-disc pl-5 space-y-1 pt-1">
            <li><strong>Tejas Kumar M S</strong> — Project lead and integration</li>
            <li><strong>Tejas N</strong> — ECG and data module</li>
            <li><strong>Prajwal M R</strong> — Dashboard, bilingual report, guardrails, PDF and documentation</li>
          </ul>
        </div>

        <div className="clinical-card p-5 space-y-2 text-xs" style={{ color: '#263238' }}>
          <h2 className="text-sm font-semibold" style={{ color: '#17324D' }}>
            Future Work (Not Implemented in v0.1)
          </h2>
          <ul className="list-disc pl-5 space-y-1" style={{ color: '#5E6B75' }}>
            <li>Long-Term AF Database (~24 h) validation after annotation verification</li>
            <li>Trained arrhythmia classifier with patient-wise split &amp; per-class sensitivity/specificity</li>
            <li>Native Kannada-speaking cardiologist evaluation of report phrasing and false alerts</li>
            <li>Approved SJICSR data study following ethics committee clearance</li>
            <li>Integration with AI-Holter-Karnataka wearable patch, TinyML edge model, and HL7 FHIR</li>
          </ul>
        </div>
      </div>
    </div>
  )
}
