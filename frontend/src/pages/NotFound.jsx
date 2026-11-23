import { Link } from 'react-router-dom'

export default function NotFound() {
  return (
    <main className="page">
      <div className="page__inner">
        <section className="card state">
          <h1>404</h1>
          <p className="state__hint">The page you are looking for does not exist.</p>
          <Link to="/" className="button button--primary">Back to dashboard</Link>
        </section>
      </div>
    </main>
  )
}
