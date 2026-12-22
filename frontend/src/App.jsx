import { navigation } from './navigation'

import { BrowserRouter, Routes, Route, Navigate, Link } from 'react-router-dom'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import { useAuth } from './context/useAuth'
import StockAdjustment from './pages/StockAdjustment'
import ProtectedRoute from './components/ProtectedRoute'

function LoadingScreen() {
  return (
    <div className="min-h-screen flex items-center justify-center">
      Loading...
    </div>
  )
}

function LoginRoute() {
  const { user, loading } = useAuth()
  if (loading) return <LoadingScreen />
  return user ? <Navigate to="/dashboard" replace /> : <Login />
}

function AccessDenied() {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-slate-100">
      <h1 className="text-4xl font-bold text-red-600">
        Access Denied
      </h1>

      <p className="text-slate-600 mt-3">
        You do not have permission to access this page.
      </p>

      <Link
        to="/dashboard"
        className="mt-6 bg-[#142B4A] text-white px-6 py-3 rounded-lg"
      >
        Return to Dashboard
      </Link>
    </div>
  )
}

function PlaceholderPage({ title }) {
  return (
    <div className="min-h-screen bg-slate-100 p-8">
      <h1 className="text-3xl font-bold text-slate-800">
        {title}
      </h1>

      <p className="mt-3 text-slate-500">
        This page is under development.
      </p>

      <Link
        to="/dashboard"
        className="inline-block mt-6 text-blue-700 hover:underline"
      >
        Return to Dashboard
      </Link>
    </div>
  )
}

const pages = {
  '/dashboard': <Dashboard />,
  '/adjustments': <StockAdjustment />,
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginRoute />} />
        {navigation.map(({ path, label, allowed }) => (
          <Route key={path} path={path} element={
            <ProtectedRoute allowed={allowed}>
              {pages[path] ?? <PlaceholderPage title={label} />}
            </ProtectedRoute>
          } />
        ))}
        <Route path="/access-denied" element={<AccessDenied />} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
