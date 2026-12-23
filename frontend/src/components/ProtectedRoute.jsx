import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/useAuth'
import DashboardLayout from './layout/DashboardLayout'

export default function ProtectedRoute({ children, allowed }) {
  const { user, loading } = useAuth()
  if (loading) return <p>Loading...</p>
  if (!user) return <Navigate to="/login" replace />
  if (allowed && !allowed(user)) return <Navigate to="/access-denied" replace />
  return <DashboardLayout>{children}</DashboardLayout>
}
