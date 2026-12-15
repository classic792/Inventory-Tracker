
import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

function ProtectedRoute({ children, permission }) {
  const { user } = useAuth()

  if (!user) {
    return <Navigate to="/login" replace />
  }

  if (permission && !user[permission]) {
    return <h2>Access Denied: You do not have permission.</h2>
  }

  return children
}

export default ProtectedRoute
