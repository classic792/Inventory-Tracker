import { useState } from 'react'
import ScannerStatus from './components/ScannerStatus'

import Directory from './pages/Directory'
import Batches from './pages/Batches'
import Users from './pages/Users'
import Transfers from './pages/Transfers'
import Reports from './pages/Reports'
import Inventory from './pages/Inventory'
import Items from './pages/Items'
import Adjustments from './pages/Adjustments'
import Requests from './pages/Requests'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from './context/useAuth'
import Notifications from './pages/Notifications'
import Movements from './pages/Movements'
import ProtectedRoute from './components/ProtectedRoute'
import Sidebar from './components/Sidebar'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import './App.css'


function AppLayout({ children }) {
  return (
    <div className="app-layout">
      <Sidebar />
      <main className="main-content">
        {import.meta.env.DEV && <ScannerStatus/>}
        {children}
      </main>
    </div>
  )
}

function AppRoutes() {
  const [receiptDraft, setReceiptDraft] = useState(null)
  const { user, loading } = useAuth()

  if (loading) return <p>Loading...</p>

  return (
    <Routes>
      <Route
        path="/login"
        element={user ? <Navigate to="/" replace /> : <Login />}
      />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <AppLayout><Dashboard /></AppLayout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/items"
        element={
          <ProtectedRoute permission="can_edit_master_data">
            <AppLayout><Items setReceiptDraft={setReceiptDraft} /></AppLayout>
          </ProtectedRoute>
        }
      />

      <Route path="/locations" element={<ProtectedRoute><AppLayout><Directory key="locations" resource="locations" /></AppLayout></ProtectedRoute>} />
      <Route path="/suppliers" element={<ProtectedRoute permission="can_edit_master_data"><AppLayout><Directory key="suppliers" resource="suppliers" /></AppLayout></ProtectedRoute>} />
      <Route path="/batches" element={<ProtectedRoute><AppLayout><Batches /></AppLayout></ProtectedRoute>} />

      <Route path="/notifications" element={<ProtectedRoute><AppLayout><Notifications /></AppLayout></ProtectedRoute>} />
      <Route path="/movements" element={<ProtectedRoute><AppLayout><Movements draft={receiptDraft} setDraft={setReceiptDraft} /></AppLayout></ProtectedRoute>} />
      <Route
        path="/inventory"
        element={
          <ProtectedRoute>
            <AppLayout><Inventory /></AppLayout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/adjustments"
        element={
          <ProtectedRoute>
            <AppLayout><Adjustments /></AppLayout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/requests"
        element={
          <ProtectedRoute>
            <AppLayout><Requests /></AppLayout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/transfers"
        element={
          <ProtectedRoute>
            <AppLayout><Transfers /></AppLayout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/reports"
        element={
          <ProtectedRoute>
            <AppLayout><Reports /></AppLayout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/users"
        element={
          <ProtectedRoute>
            {user?.role_name?.toLowerCase() === 'admin'
              ? <AppLayout><Users /></AppLayout>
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
      <AppRoutes />
    </BrowserRouter>
  )
}

export default App
