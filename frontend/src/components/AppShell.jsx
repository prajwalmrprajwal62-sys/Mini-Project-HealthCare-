import {
  ChevronRight,
  Database,
  FileAudio2,
  FileText,
  Info,
  LayoutDashboard,
  ListChecks,
  UserRound,
} from 'lucide-react'
import { UI_STRINGS, tr } from '../data/i18n'
import PrototypeBanner from './PrototypeBanner'
import StatusBadge from './StatusBadge'

const NAV_MAIN = [
  { id: 'overview', icon: LayoutDashboard },
  { id: 'recordings', icon: FileAudio2 },
  { id: 'events', icon: ListChecks },
  { id: 'reports', icon: FileText },
]

const NAV_REF = [
  { id: 'datasets', icon: Database },
  { id: 'system', icon: Info },
]

export default function AppShell({
  activePage,
  onNavigate,
  language,
  onLanguageChange,
  role,
  onRoleChange,
  recordingId,
  reportStatus,
  children,
}) {
  const t = UI_STRINGS[language] || UI_STRINGS.en
  const pageTitle = t.nav[activePage] || activePage

  return (
    <div className="min-h-screen flex" style={{ backgroundColor: '#F5F7F8', color: '#263238' }}>
      {/* Fixed left sidebar (clinical layout inspired by reference template) */}
      <aside
        className="w-60 shrink-0 hidden md:flex flex-col justify-between border-r sticky top-0 h-screen"
        style={{ backgroundColor: '#FFFFFF', borderColor: '#D9E1E6' }}
      >
        <div>
          <div className="px-5 py-4 border-b" style={{ borderColor: '#E8EEF2' }}>
            <div className="flex items-center gap-2.5">
              <img
                src="/favicon.svg"
                alt="CardioReport-Kannada"
                className="w-8 h-8 rounded-full shrink-0"
              />
              <div className="min-w-0">
                <div className="text-sm font-semibold truncate" style={{ color: '#17324D' }}>
                  {t.appName}
                </div>
                <div className="text-[11px] truncate" style={{ color: '#5E6B75' }}>
                  {t.projectTag}
                </div>
              </div>
            </div>
          </div>

          <div className="px-3 py-4">
            <div
              className="px-2.5 mb-2 text-[11px] font-semibold uppercase tracking-wider"
              style={{ color: '#5E6B75' }}
            >
              {t.navSectionMain}
            </div>
            <nav className="space-y-0.5" aria-label={tr('Primary navigation')}>
              {NAV_MAIN.map(({ id, icon: Icon }) => {
                const active = activePage === id
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => onNavigate(id)}
                    className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded text-sm text-left cursor-pointer transition-colors"
                    style={{
                      backgroundColor: active ? '#EAF2F7' : 'transparent',
                      color: active ? '#17324D' : '#5E6B75',
                      fontWeight: active ? 600 : 500,
                      borderLeft: active ? '3px solid #17324D' : '3px solid transparent',
                    }}
                  >
                    <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span className={language === 'kn' ? 'kn-text text-[13px]' : ''}>
                      {t.nav[id]}
                    </span>
                  </button>
                )
              })}
            </nav>

            <div
              className="px-2.5 mt-6 mb-2 text-[11px] font-semibold uppercase tracking-wider"
              style={{ color: '#5E6B75' }}
            >
              {t.navSectionRef}
            </div>
            <nav className="space-y-0.5" aria-label={tr('Reference navigation')}>
              {NAV_REF.map(({ id, icon: Icon }) => {
                const active = activePage === id
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => onNavigate(id)}
                    className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded text-sm text-left cursor-pointer transition-colors"
                    style={{
                      backgroundColor: active ? '#EAF2F7' : 'transparent',
                      color: active ? '#17324D' : '#5E6B75',
                      fontWeight: active ? 600 : 500,
                      borderLeft: active ? '3px solid #17324D' : '3px solid transparent',
                    }}
                  >
                    <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span className={language === 'kn' ? 'kn-text text-[13px]' : ''}>
                      {t.nav[id]}
                    </span>
                  </button>
                )
              })}
            </nav>
          </div>
        </div>

        <div className="px-4 py-3.5 border-t text-[11px] leading-relaxed" style={{ borderColor: '#E8EEF2', color: '#5E6B75' }}>
          <div className="font-medium" style={{ color: '#263238' }}>
            {tr('v0.1 research prototype')}
          </div>
          <div className="mt-1">{t.sidebarFooter}</div>
        </div>
      </aside>

      {/* Main content column */}
      <div className="flex-1 min-w-0 flex flex-col">
        <PrototypeBanner text={t.safetyBanner} />

        {/* Calm top header */}
        <header
          className="px-5 py-3 border-b flex flex-wrap items-center justify-between gap-3 sticky top-0 z-20"
          style={{ backgroundColor: '#FFFFFF', borderColor: '#D9E1E6' }}
        >
          <div className="flex items-center gap-3 min-w-0">
            <div className="md:hidden font-semibold text-sm" style={{ color: '#17324D' }}>
              {t.appName}
            </div>
            <div className="flex items-center gap-2 text-xs" style={{ color: '#5E6B75' }}>
              <span className="font-medium" style={{ color: '#17324D' }}>
                {t.appName}
              </span>
              <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
              <span className="truncate">{pageTitle}</span>
            </div>
          </div>

          <div className="flex items-center gap-3 flex-wrap">
            <div
              className="px-2.5 py-1 rounded border text-xs tabular-nums"
              style={{ backgroundColor: '#F5F7F8', borderColor: '#D9E1E6', color: '#263238' }}
            >
              <span style={{ color: '#5E6B75' }}>{tr('Recording:')} </span>
              <strong className="font-semibold">{recordingId || tr('None')}</strong>
            </div>

            <StatusBadge status={reportStatus || 'pending_review'} />

            <div className="inline-flex items-center gap-1.5">
              <span
                className="hidden sm:inline-flex items-center gap-1 text-[11px] font-medium"
                style={{ color: '#5E6B75' }}
              >
                <UserRound className="w-3.5 h-3.5" aria-hidden="true" />
                {tr('Demo role')}
              </span>
              <div
                className="inline-flex border rounded overflow-hidden text-xs"
                style={{ borderColor: '#D9E1E6' }}
                role="group"
                aria-label={tr('Demo role')}
              >
                <button
                  type="button"
                  aria-pressed={role === 'technician'}
                  onClick={() => onRoleChange('technician')}
                  className="px-2.5 py-1 font-medium cursor-pointer"
                  style={{
                    backgroundColor: role === 'technician' ? '#2E6F73' : '#FFFFFF',
                    color: role === 'technician' ? '#FFFFFF' : '#5E6B75',
                  }}
                >
                  {tr('Technician')}
                </button>
                <button
                  type="button"
                  aria-pressed={role === 'cardiologist'}
                  onClick={() => onRoleChange('cardiologist')}
                  className="px-2.5 py-1 font-medium cursor-pointer"
                  style={{
                    backgroundColor: role === 'cardiologist' ? '#17324D' : '#FFFFFF',
                    color: role === 'cardiologist' ? '#FFFFFF' : '#5E6B75',
                  }}
                >
                  {tr('Cardiologist')}
                </button>
              </div>
            </div>

            <div
              className="inline-flex border rounded overflow-hidden text-xs"
              style={{ borderColor: '#D9E1E6' }}
              role="group"
              aria-label={tr('Display language')}
            >
              <button
                type="button"
                onClick={() => onLanguageChange('en')}
                className="px-2.5 py-1 font-medium cursor-pointer"
                style={{
                  backgroundColor: language === 'en' ? '#17324D' : '#FFFFFF',
                  color: language === 'en' ? '#FFFFFF' : '#5E6B75',
                }}
              >
                English
              </button>
              <button
                type="button"
                onClick={() => onLanguageChange('kn')}
                className="px-2.5 py-1 font-medium cursor-pointer kn-text"
                style={{
                  backgroundColor: language === 'kn' ? '#17324D' : '#FFFFFF',
                  color: language === 'kn' ? '#FFFFFF' : '#5E6B75',
                }}
              >
                ಕನ್ನಡ
              </button>
            </div>
          </div>
        </header>

        {/* Mobile navigation strip */}
        <div
          className="md:hidden px-3 py-2 border-b flex items-center gap-1.5 overflow-x-auto"
          style={{ backgroundColor: '#FFFFFF', borderColor: '#D9E1E6' }}
        >
          {[...NAV_MAIN, ...NAV_REF].map(({ id }) => {
            const active = activePage === id
            return (
              <button
                key={id}
                type="button"
                onClick={() => onNavigate(id)}
                className="px-2.5 py-1 rounded text-xs font-medium whitespace-nowrap cursor-pointer"
                style={{
                  backgroundColor: active ? '#EAF2F7' : '#F5F7F8',
                  color: active ? '#17324D' : '#5E6B75',
                  border: active ? '1px solid #C6D8E4' : '1px solid #D9E1E6',
                }}
              >
                {t.nav[id]}
              </button>
            )
          })}
        </div>

        <main className="flex-1 p-5 lg:p-6 max-w-[1440px] w-full mx-auto">{children}</main>
      </div>
    </div>
  )
}
