
import { createContext, useContext, useEffect, useState } from 'react'
import api from '../services/api'

const AuthContext = createContext()

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const restoreLogin = async () => {
      const token = localStorage.getItem('token')

      if (!token) {
        setLoading(false)
        return
      }

      try {
        const response = await api.get('/api/auth/me')
        setUser(response.data)
      } catch {
        localStorage.removeItem('token')
      } finally {
        setLoading(false)
      }
    }

    restoreLogin()
  }, [])

  const login = async (email, password) => {
    const response = await api.post('/api/auth/login', {
      email,
      password,
    })

    localStorage.setItem('token', response.data.access_token)

    const userResponse = await api.get('/api/auth/me')
    setUser(userResponse.data)
  }

  const logout = () => {
    localStorage.removeItem('token')
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, login, logout, loading }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
