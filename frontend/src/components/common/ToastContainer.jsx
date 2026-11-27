import { Check, Info, X } from 'lucide-react'

const ICONS = { success: Check, error: X, info: Info }

export default function ToastContainer({ toasts, onDismiss }) {
  return (
    <div className="toast-stack" role="status" aria-live="polite">
      {toasts.map((toast) => {
        const Icon = ICONS[toast.variant]
        return (
          <div key={toast.id} className={`toast toast--${toast.variant}`}>
            <Icon size={18} />
            <p>{toast.message}</p>
            <button
              type="button"
              className="icon-button"
              aria-label="Dismiss notification"
              onClick={() => onDismiss(toast.id)}
            >
              <X size={16} />
            </button>
          </div>
        )
      })}
    </div>
  )
}
