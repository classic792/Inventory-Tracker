
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import ProtectedRoute from './components/ProtectedRoute'
import Sidebar from './components/Sidebar'
import Login from './pages/Login'
import './App.css'

function Dashboard() {
  return <h1>Inventory Dashboard</h1>
}

function Items() {
  return <h1>Manage Items</h1>
}

function Users() {
  return <h1>Manage Users</h1>
}

function AppRoutes() {
  const { user, loading } = useAuth()

  if (loading) return <p>Loading...</p>

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" /> : <Login />} />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <div className="app-layout">
              <Sidebar />
              <main className="main-content">
                <Dashboard />
              </main>
            </div>
          </ProtectedRoute>
        }
      />

      <Route
        path="/items"
        element={
          <ProtectedRoute permission="can_edit_master_data">
            <div className="app-layout">
              <Sidebar />
              <main className="main-content"><Items /></main>
            </div>
          </ProtectedRoute>
        }
      />

      <Route
        path="/users"
        element={
          <ProtectedRoute>
            {user?.role_name?.toLowerCase() === 'admin'
              ? <div className="app-layout"><Sidebar /><main className="main-content"><Users /></main></div>
              : <h2>Access Denied</h2>}
          </ProtectedRoute>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
