import { ScanFace } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import FormField from '../components/common/FormField'
import useToast from '../hooks/useToast'
import { EMAIL_PATTERN } from '../utils/validation'

export default function Login() {
  const navigate = useNavigate()
  const toast = useToast()
  const [values, setValues] = useState({ email: '', password: '' })
  const [errors, setErrors] = useState({})

  const handleChange = (event) => {
    const { name, value } = event.target
    setValues((current) => ({ ...current, [name]: value }))
  }

  const handleSubmit = (event) => {
    event.preventDefault()
    const found = {}
    if (!EMAIL_PATTERN.test(values.email.trim())) found.email = 'Enter a valid email address'
    if (!values.password) found.password = 'Enter your password'
    setErrors(found)
    if (Object.keys(found).length > 0) return

    toast.info('Preview mode: sign-in is connected to the backend in Phase 3.')
    navigate('/')
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="auth-card__brand">
          <span className="auth-card__logo">
            <ScanFace size={28} />
          </span>
          <h1>Smart Face Attendance</h1>
          <p>Sign in to manage your classes</p>
        </div>

        <form className="form-stack" onSubmit={handleSubmit} noValidate>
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
              autoComplete="current-password"
              className="input"
              value={values.password}
              onChange={handleChange}
              aria-invalid={Boolean(errors.password)}
            />
          </FormField>

          <button type="submit" className="button button--primary button--block">
            Sign in
          </button>
        </form>

        <p className="auth-card__note">Preview build: any valid-looking email and password opens the dashboard.</p>
      </section>
    </main>
  )
}
