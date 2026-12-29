import { tr } from '../data/i18n'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

export default function HeartRateTrendChart({ series }) {
  if (!series || series.length === 0) {
    return (
      <div className="h-[180px] flex items-center justify-center text-xs" style={{ color: '#5E6B75' }}>
        {tr('Not enough complete minutes to display a one-minute trend.')}
      </div>
    )
  }

  return (
    <div className="h-[185px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={series} margin={{ top: 8, right: 14, left: -14, bottom: 4 }}>
          <CartesianGrid stroke="#EEF2F5" vertical={false} />
          <XAxis
            dataKey="minute"
            tick={{ fontSize: 11, fill: '#5E6B75' }}
            tickLine={false}
            axisLine={{ stroke: '#D9E1E6' }}
            unit="m"
          />
          <YAxis
            tick={{ fontSize: 11, fill: '#5E6B75' }}
            tickLine={false}
            axisLine={{ stroke: '#D9E1E6' }}
            domain={['dataMin - 5', 'dataMax + 5']}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: '#FFFFFF',
              border: '1px solid #D9E1E6',
              borderRadius: '4px',
              fontSize: '12px',
              color: '#263238',
            }}
            formatter={(value) => [`${value} bpm`, tr('Mean HR')]}
            labelFormatter={(label) => tr('Minute {n}', { n: label })}
          />
          <Line
            type="monotone"
            dataKey="bpm"
            stroke="#2E6F73"
            strokeWidth={1.8}
            dot={false}
            activeDot={{ r: 3.5, fill: '#17324D' }}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
