import { Inbox } from 'lucide-react'

export default function EmptyState({ icon: Icon = Inbox, title, message, action }) {
  return (
    <div className="state">
      <span className="state__icon">
        <Icon size={24} />
      </span>
      <h3>{title}</h3>
      {message && <p className="state__message">{message}</p>}
      {action}
    </div>
  )
}
