import { ShieldAlert } from 'lucide-react'
import { tr } from '../data/i18n'

export default function PrototypeBanner({ text }) {
  return (
    <footer
      className="w-full px-5 py-2.5 border-t flex items-center gap-2 text-xs font-medium mt-auto"
      style={{
        backgroundColor: '#FCF6E8',
        borderColor: '#E8CE92',
        color: '#6E470A',
      }}
      role="status"
      aria-label={tr('Research prototype safety notice')}
    >
      <ShieldAlert className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{text}</span>
    </footer>
  )
}
