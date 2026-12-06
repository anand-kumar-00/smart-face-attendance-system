import { ScanFace } from 'lucide-react'
import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'

import FormField from '../components/common/FormField'
import useAuth from '../hooks/useAuth'
import useToast from '../hooks/useToast'
import { EMAIL_PATTERN } from '../utils/validation'

export default function Login() {
  const navigate = useNavigate()
  const toast = useToast()
  const { user, isLoading, signIn, signUp } = useAuth()
  const [mode, setMode] = useState('login')
  const [values, setValues] = useState({ name: '', email: '', password: '' })
  const [errors, setErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)

  if (!isLoading && user) return <Navigate to="/" replace />

  const handleChange = (event) => {
    const { name, value } = event.target
    setValues((current) => ({ ...current, [name]: value }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    const found = {}
    if (mode === 'register' && values.name.trim().length < 2) found.name = 'Enter your name'
    if (!EMAIL_PATTERN.test(values.email.trim())) found.email = 'Enter a valid email address'
    if (mode === 'register' && values.password.length < 8) found.password = 'Use at least 8 characters'
    else if (!values.password) found.password = 'Enter your password'
    setErrors(found)
    if (Object.keys(found).length > 0) return

    setSubmitting(true)
    try {
      if (mode === 'register') {
        await signUp(values.name.trim(), values.email.trim().toLowerCase(), values.password)
        toast.success('Staff account created')
      } else {
        await signIn(values.email.trim().toLowerCase(), values.password)
        toast.success('Signed in')
      }
      navigate('/')
    } catch (error) {
      const detail = error.response?.data?.detail
      const fallback = mode === 'register' ? 'Unable to create account' : 'Unable to sign in'
      const status = error.response?.status
      const message = typeof detail === 'string'
        ? detail
        : status === 404
          ? 'The sign-in API is not available at the configured backend address. Check the Netlify /api proxy and backend deployment.'
          : status === 503
            ? 'The backend is temporarily unavailable. Check its database and rate-limit services, then try again.'
            : error.response
              ? fallback
              : error.request
                ? 'Cannot reach the backend. Start FastAPI on port 8000, then try again.'
                : fallback
      toast.error(message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="auth-card__brand">
          <span className="auth-card__logo"><ScanFace size={28} /></span>
          <h1>Smart Face Attendance</h1>
          <p>{mode === 'login' ? 'Sign in to manage attendance' : 'Create a staff account'}</p>
        </div>

        <form className="form-stack" onSubmit={handleSubmit} noValidate>
          {mode === 'register' && (
            <FormField label="Name" htmlFor="login-name" error={errors.name}>
              <input
                id="login-name"
                name="name"
                className="input"
                value={values.name}
                onChange={handleChange}
                aria-invalid={Boolean(errors.name)}
                autoComplete="name"
              />
            </FormField>
          )}
          <FormField label="Email" htmlFor="login-email" error={errors.email}>
            <input
              id="login-email"
              name="email"
              type="email"
              autoComplete="email"
              className="input"
              value={values.email}
              onChange={handleChange}
              aria-invalid={Boolean(errors.email)}
              autoFocus
            />
          </FormField>
          <FormField label="Password" htmlFor="login-password" error={errors.password}>
            <input
              id="login-password"
              name="password"
              type="password"
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              className="input"
              value={values.password}
              onChange={handleChange}
              aria-invalid={Boolean(errors.password)}
            />
          </FormField>
          <button type="submit" className="button button--primary button--block" disabled={submitting}>
            {submitting ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create staff account'}
          </button>
        </form>
        <p className="auth-card__hint">
          Administrator accounts are provisioned by the system administrator.
        </p>
        <button
          type="button"
          className="button button--secondary button--block"
          onClick={() => {
            setMode((current) => (current === 'login' ? 'register' : 'login'))
            setErrors({})
          }}
        >
          {mode === 'login' ? 'Create a staff account' : 'Already have an account? Sign in'}
        </button>
      </section>
    </main>
  )
}
