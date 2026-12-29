import { ExternalLink, Shield } from 'lucide-react'
import { UI_STRINGS, tr } from '../data/i18n'

export default function DatasetInformation({ language, datasetsPayload }) {
  const t = UI_STRINGS[language] || UI_STRINGS.en
  const datasets = datasetsPayload?.datasets || []
  const glossary = datasetsPayload?.glossary || []

  return (
    <div className="space-y-5">
      <div>
        <h1 className={`text-xl font-semibold ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#17324D' }}>
          {t.datasetsTitle}
        </h1>
        <p className={`text-sm mt-0.5 ${language === 'kn' ? 'kn-text' : ''}`} style={{ color: '#5E6B75' }}>
          {t.datasetsSubtitle}
        </p>
      </div>

      {/* Public research data only box */}
      <div
        className="px-4 py-3.5 rounded border flex items-start gap-3 text-sm"
        style={{ backgroundColor: '#EAF2F7', borderColor: '#C6D8E4', color: '#17324D' }}
      >
        <Shield className="w-4 h-4 shrink-0 mt-0.5" />
        <div>
          <strong className="font-semibold">{tr('Public research data only.')}</strong>{' '}
          <span className="text-xs block mt-0.5" style={{ color: '#263238' }}>
            {tr('Sri Jayadeva Institute of Cardiovascular Sciences and Research (SJICSR) patient data is not included in this student prototype. Any future hospital-data validation requires formal ethics committee approval and institutional permission.')}
          </span>
        </div>
      </div>

      {/* Dataset cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {datasets.map((ds) => (
          <div key={ds.id} className="clinical-card p-5 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold" style={{ color: '#17324D' }}>
                  {ds.name}
                </h2>
                <p className="text-xs mt-0.5" style={{ color: '#5E6B75' }}>
                  {tr(ds.status)}
                </p>
              </div>
              <a
                href={ds.source_url}
                target="_blank"
                rel="noreferrer"
                className="text-xs inline-flex items-center gap-1 shrink-0"
                style={{ color: '#2E6F73' }}
              >
                PhysioNet <ExternalLink className="w-3 h-3" />
              </a>
            </div>

            <div className="grid grid-cols-2 gap-y-2 gap-x-4 text-xs pt-2 border-t" style={{ borderColor: '#E8EEF2' }}>
              <div>
                <span style={{ color: '#5E6B75' }}>{tr('Total records in database:')} </span>
                <strong className="tabular-nums">{ds.records_total}</strong>
              </div>
              <div>
                <span style={{ color: '#5E6B75' }}>{tr('Sampling frequency:')} </span>
                <strong className="tabular-nums">{ds.sampling_frequency_hz} Hz</strong>
              </div>
              <div>
                <span style={{ color: '#5E6B75' }}>{tr('Record duration:')} </span>
                <strong>{tr(ds.duration)}</strong>
              </div>
              <div>
                <span style={{ color: '#5E6B75' }}>{tr('Licence:')} </span>
                <strong>{tr(ds.license)}</strong>
              </div>
              <div className="col-span-2">
                <span style={{ color: '#5E6B75' }}>{tr('Channels:')} </span>
                <strong>{tr(ds.channels)}</strong>
              </div>
              <div className="col-span-2">
                <span style={{ color: '#5E6B75' }}>{tr('Annotations:')} </span>
                <strong>{tr(ds.annotations)}</strong>
              </div>
              {ds.records_used && ds.records_used.length > 0 && (
                <div className="col-span-2">
                  <span style={{ color: '#5E6B75' }}>{tr('Bundled locally:')} </span>
                  <strong className="tabular-nums">{ds.records_used.join(', ')}</strong>
                </div>
              )}
              <div className="col-span-2 pt-1" style={{ color: '#5E6B75' }}>
                <strong style={{ color: '#263238' }}>{tr('Intended use:')} </strong>
                {tr(ds.intended_use)}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Starter Bilingual Glossary */}
      <div className="clinical-card overflow-hidden">
        <div className="px-4 py-3 border-b" style={{ borderColor: '#E8EEF2' }}>
          <h2 className="text-sm font-semibold" style={{ color: '#17324D' }}>
            {tr('Approved Starter English–Kannada Terminology Glossary')}
          </h2>
          <p className="text-xs mt-0.5" style={{ color: '#5E6B75' }}>
            {tr('Deterministic phrasing foundation used in report drafts. Requires native Kannada-speaking clinician review prior to clinical use.')}
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr style={{ backgroundColor: '#F5F7F8', color: '#5E6B75' }}>
                <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>{tr('English term')}</th>
                <th className="py-2 px-4 font-semibold border-b" style={{ borderColor: '#E8EEF2' }}>{tr('Kannada draft term')}</th>
              </tr>
            </thead>
            <tbody>
              {glossary.map((row, idx) => (
                <tr key={idx} className="border-b last:border-b-0" style={{ borderColor: '#EEF2F5' }}>
                  <td className="py-2 px-4 font-medium" lang="en" style={{ color: '#263238' }}>
                    {row.english}
                  </td>
                  <td className="py-2 px-4 kn-text" lang="kn" style={{ color: '#17324D' }}>
                    {row.kannada}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
