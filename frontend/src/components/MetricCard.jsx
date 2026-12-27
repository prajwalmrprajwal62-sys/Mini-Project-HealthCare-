export default function MetricCard({ label, value, meta, children }) {
  return (
    <div className="clinical-card px-4 py-3.5 flex flex-col justify-between min-h-[96px]">
      <div className="text-xs font-medium uppercase tracking-wide" style={{ color: '#5E6B75' }}>
        {label}
      </div>
      <div className="mt-1.5 flex items-baseline gap-2 flex-wrap">
        {children ? (
          children
        ) : (
          <span className="text-xl font-semibold tabular-nums" style={{ color: '#17324D' }}>
            {value}
          </span>
        )}
      </div>
      {meta && (
        <div className="mt-1 text-xs" style={{ color: '#5E6B75' }}>
          {meta}
        </div>
      )}
    </div>
  )
}
