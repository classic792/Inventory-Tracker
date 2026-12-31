import { disconnectScanner } from '../services/scanner'
import { useCallback, useEffect, useState } from 'react'
import api from '../services/api'
import { AuthContext } from './authContext'

const tokenKey = 'token'

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null)
  const [loading, setLoading] = useState(() => Boolean(localStorage.getItem(tokenKey)))

  const logout = useCallback(() => {
    disconnectScanner()
    localStorage.removeItem(tokenKey)
    setSession(null)
    setLoading(false)
  }, [])

  const refreshUser = useCallback(async (signal) => {
    const token = localStorage.getItem(tokenKey)
    if (!token) return
    try {
      const { data } = await api.get('/api/auth/me', { signal })
      if (!signal?.aborted && token === localStorage.getItem(tokenKey)) {
        setSession({ token, user: data })
      }
    } catch (error) {
      if (!signal?.aborted && token === localStorage.getItem(tokenKey)) logout()
      throw error
    }
  }, [logout])

  useEffect(() => {
    const controller = new AbortController()
    async function restore() {
      try {
        await refreshUser(controller.signal)
      } catch {
        // refreshUser already cleared the failed session.
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }
    restore()

    const reset = () => setSession(null)
    const sync = event => {
      if (!event.key || event.key === tokenKey) window.location.reload()
    }
    window.addEventListener('auth:unauthorized', reset)
    window.addEventListener('storage', sync)
    return () => {
      controller.abort()
      window.removeEventListener('auth:unauthorized', reset)
      window.removeEventListener('storage', sync)
    }
  }, [refreshUser])

  async function login(email, password) {
    const { data } = await api.post('/api/auth/login', { email, password })
    if (!data.access_token) throw new Error('Missing access token')
    localStorage.setItem(tokenKey, data.access_token)
    await refreshUser()
    return data
  }

  const user = session?.user ?? null
  const value = {
    token: session?.token ?? null,
    user,
    loading,
    login,
    logout,
    refreshUser,
    role_name: user?.role_name,
    can_approve_adjustments: user?.can_approve_adjustments ?? false,
    can_edit_master_data: user?.can_edit_master_data ?? false,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
