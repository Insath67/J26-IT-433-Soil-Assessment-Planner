import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useAuth } from './useAuth'

export default function AccountPage() {
  const { user, refreshProfile } = useAuth()
  const { t, i18n } = useTranslation()
  const [error, setError] = useState('')

  useEffect(() => {
    refreshProfile().catch((requestError) => setError(requestError.message))
  }, [refreshProfile])

  const createdAt = user?.created_at
    ? new Intl.DateTimeFormat(i18n.resolvedLanguage || 'en', {
      dateStyle: 'medium',
    }).format(new Date(user.created_at))
    : ''

  return (
    <main className="auth-page" id="content">
      <section className="auth-card account-card" aria-labelledby="account-title">
        <p className="site-eyebrow">{t('auth.eyebrow')}</p>
        <h1 id="account-title">{t('auth.accountTitle')}</h1>
        {error && <p className="auth-error" role="alert">{error}</p>}
        <dl className="account-details">
          <div>
            <dt>{t('auth.email')}</dt>
            <dd>{user?.email}</dd>
          </div>
          <div>
            <dt>{t('auth.role')}</dt>
            <dd>{user?.role}</dd>
          </div>
          <div>
            <dt>{t('auth.memberSince')}</dt>
            <dd>{createdAt}</dd>
          </div>
        </dl>
      </section>
    </main>
  )
}
