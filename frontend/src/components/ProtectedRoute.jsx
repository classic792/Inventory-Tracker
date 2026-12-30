import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/useAuth'

export default function ProtectedRoute({ children, allowed, permission }) {
  const { user, loading } = useAuth()
  if (loading) return <p>Loading...</p>
  if (!user) return <Navigate to="/login" replace />
  if (allowed && !allowed(user)) return <Navigate to="/access-denied" replace />
  if (permission && !user[permission]) return <Navigate to="/" replace />
  return children
}
