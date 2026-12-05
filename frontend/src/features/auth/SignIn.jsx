import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuth } from './useAuth'

export default function SignIn() {
  const { login, isLoading, authError } = useAuth()
  const { t } = useTranslation()
  const location = useLocation()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setIsSubmitting(true)
    try {
      await login(email, password)
      const returnPath = location.state?.from?.pathname
      const safeReturnPath = returnPath?.startsWith('/') && !returnPath.startsWith('//')
        ? returnPath
        : '/account'
      navigate(safeReturnPath, { replace: true })
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="auth-page" id="content">
      <section className="auth-card" aria-labelledby="sign-in-title">
        <p className="site-eyebrow">{t('auth.eyebrow')}</p>
        <h1 id="sign-in-title">{t('auth.signInTitle')}</h1>
        <p className="auth-description">{t('auth.signInDescription')}</p>
        {location.state?.notice && (
          <p className="auth-success" role="status">{location.state.notice}</p>
        )}
        {authError && <p className="auth-error" role="alert">{authError}</p>}
        {error && <p className="auth-error" role="alert">{error}</p>}

        <form className="auth-form" onSubmit={handleSubmit}>
          <label htmlFor="sign-in-email">{t('auth.email')}</label>
          <input
            id="sign-in-email"
            autoComplete="email"
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />

          <label htmlFor="sign-in-password">{t('auth.password')}</label>
          <input
            id="sign-in-password"
            autoComplete="current-password"
            type="password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />

          <button type="submit" disabled={isLoading || isSubmitting}>
            {isSubmitting ? t('auth.working') : t('auth.signIn')}
          </button>
        </form>

        <p className="auth-switch">
          {t('auth.noAccount')} <Link to="/sign-up">{t('auth.signUp')}</Link>
        </p>
      </section>
    </main>
  )
}
