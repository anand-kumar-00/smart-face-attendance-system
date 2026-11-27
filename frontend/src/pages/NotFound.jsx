import { Link } from 'react-router-dom'

export default function NotFound() {
  return (
    <section className="card state">
      <h1>404</h1>
      <p className="state__message">The page you are looking for does not exist.</p>
      <Link to="/" className="button button--primary">
        Back to dashboard
      </Link>
    </section>
  )
}
