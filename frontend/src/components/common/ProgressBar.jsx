import { getPercentageVariant } from '../../utils/attendance'

export default function ProgressBar({ value, showLabel = true }) {
  const safeValue = Math.min(100, Math.max(0, value))

  return (
    <div className="progress">
      <div
        className="progress__track"
        role="progressbar"
        aria-valuenow={safeValue}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className={`progress__fill progress__fill--${getPercentageVariant(safeValue)}`}
          style={{ width: `${safeValue}%` }}
        />
      </div>
      {showLabel && <span className="progress__label">{safeValue.toFixed(1)}%</span>}
    </div>
  )
}
