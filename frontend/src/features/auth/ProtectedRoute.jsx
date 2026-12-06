import { Navigate, useLocation } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuth } from './useAuth'

export default function ProtectedRoute({ children }) {
  const { isLoading, user } = useAuth()
  const location = useLocation()
  const { t } = useTranslation()

  if (isLoading) {
    return (
      <main className="auth-page" id="content">
        <p role="status">{t('common.loading')}</p>
      </main>
    )
  }

  if (!user) {
    return <Navigate to="/sign-in" replace state={{ from: location }} />
  }

  return children
}
