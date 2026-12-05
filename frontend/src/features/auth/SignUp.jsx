import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuth } from './useAuth'

export default function SignUp() {
  const { register, isLoading } = useAuth()
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    if (password !== confirmPassword) {
      setError(t('auth.passwordMismatch'))
      return
    }

    setIsSubmitting(true)
    try {
      await register(email, password)
      navigate('/sign-in', {
        replace: true,
        state: { notice: t('auth.registerSuccess') },
      })
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="auth-page" id="content">
      <section className="auth-card" aria-labelledby="sign-up-title">
        <p className="site-eyebrow">{t('auth.eyebrow')}</p>
        <h1 id="sign-up-title">{t('auth.signUpTitle')}</h1>
        <p className="auth-description">{t('auth.signUpDescription')}</p>
        {error && <p className="auth-error" role="alert">{error}</p>}

        <form className="auth-form" onSubmit={handleSubmit}>
          <label htmlFor="sign-up-email">{t('auth.email')}</label>
          <input
            id="sign-up-email"
            autoComplete="email"
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />

          <label htmlFor="sign-up-password">{t('auth.password')}</label>
          <input
            id="sign-up-password"
            autoComplete="new-password"
            type="password"
            minLength={12}
            maxLength={128}
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <p className="auth-hint">{t('auth.passwordRequirement')}</p>

          <label htmlFor="sign-up-confirm-password">{t('auth.confirmPassword')}</label>
          <input
            id="sign-up-confirm-password"
            autoComplete="new-password"
            type="password"
            minLength={12}
            maxLength={128}
            required
            value={confirmPassword}
            onChange={(event) => setConfirmPassword(event.target.value)}
          />

          <button type="submit" disabled={isLoading || isSubmitting}>
            {isSubmitting ? t('auth.working') : t('auth.createAccount')}
          </button>
        </form>

        <p className="auth-switch">
          {t('auth.haveAccount')} <Link to="/sign-in">{t('auth.signIn')}</Link>
        </p>
      </section>
    </main>
  )
}
