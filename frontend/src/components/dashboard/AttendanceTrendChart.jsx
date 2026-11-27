import EmptyState from '../common/EmptyState'

const WIDTH = 640
const HEIGHT = 260
const PADDING = { top: 24, right: 20, bottom: 34, left: 40 }
const GRID_VALUES = [0, 25, 50, 75, 100]

/** data: [{ date, label, value }] where value is a percentage from 0 to 100. */
export default function AttendanceTrendChart({ data }) {
  if (data.length === 0) {
    return (
      <EmptyState
        title="No trend yet"
        message="The trend appears after attendance sessions have been recorded."
      />
    )
  }

  const innerWidth = WIDTH - PADDING.left - PADDING.right
  const innerHeight = HEIGHT - PADDING.top - PADDING.bottom
  const baseY = PADDING.top + innerHeight
  const stepX = data.length > 1 ? innerWidth / (data.length - 1) : 0
  const toY = (value) => baseY - (value / 100) * innerHeight

  const points = data.map((item, index) => ({
    ...item,
    x: data.length > 1 ? PADDING.left + index * stepX : PADDING.left + innerWidth / 2,
    y: toY(item.value),
  }))

  const linePath = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x},${p.y}`).join(' ')
  const areaPath = `${linePath} L${points[points.length - 1].x},${baseY} L${points[0].x},${baseY} Z`

  return (
    <svg
      className="chart"
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      role="img"
      aria-label="Line chart of daily attendance percentage for the last 7 days"
    >
      <defs>
        <linearGradient id="trend-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.28" />
          <stop offset="100%" stopColor="#3b82f6" stopOpacity="0" />
        </linearGradient>
      </defs>

      {GRID_VALUES.map((value) => (
        <g key={value}>
          <line
            className="chart__grid"
            x1={PADDING.left}
            x2={WIDTH - PADDING.right}
            y1={toY(value)}
            y2={toY(value)}
          />
          <text className="chart__axis-label" x={PADDING.left - 8} y={toY(value) + 4} textAnchor="end">
            {value}%
          </text>
        </g>
      ))}

      <path d={areaPath} fill="url(#trend-fill)" />
      <path className="chart__line" d={linePath} />

      {points.map((point) => (
        <g key={point.date}>
          <circle className="chart__dot" cx={point.x} cy={point.y} r="4.5">
            <title>{`${point.label}: ${point.value}%`}</title>
          </circle>
          <text className="chart__value" x={point.x} y={point.y - 11}>
            {Math.round(point.value)}%
          </text>
          <text className="chart__axis-label" x={point.x} y={HEIGHT - 10} textAnchor="middle">
            {point.label}
          </text>
        </g>
      ))}
    </svg>
  )
}
