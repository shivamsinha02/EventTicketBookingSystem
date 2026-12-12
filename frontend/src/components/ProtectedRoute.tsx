import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import type { UserRole } from '../types/api'
import { Loading } from './Loading'

export function ProtectedRoute({
  roles,
}: {
  roles?: UserRole[]
}) {
  const { user, isLoading, sessionMessage } = useAuth()
  const location = useLocation()

  if (isLoading) {
    return <Loading label="Checking your session" />
  }
  if (!user) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: location, ...(sessionMessage ? { notice: sessionMessage } : {}) }}
      />
    )
  }
  if (roles && !roles.includes(user.role)) {
    return <Navigate to="/events" replace />
  }

  return <Outlet />
}
