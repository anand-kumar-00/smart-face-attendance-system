export default function LoadingState({ message = 'Loading…' }) {
  return (
    <div className="state" aria-busy="true">
      <span className="spinner" aria-hidden="true" />
      <p className="state__message">{message}</p>
    </div>
  )
}
