import { X } from 'lucide-react'

export default function ErrorState({ title = 'Something went wrong', message }) {
  return (
    <div className="state" role="alert">
      <span className="state__icon state__icon--danger">
        <X size={24} />
      </span>
      <h3>{title}</h3>
      {message && <p className="state__message">{message}</p>}
    </div>
  )
}
