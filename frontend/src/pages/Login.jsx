import { useState } from 'react'
import { Eye, EyeOff, Boxes, Loader2 } from 'lucide-react'

import { useAuth } from '../context/useAuth'
import './Login.css'


function Login() {

  const { login } = useAuth()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      await login(email.trim(), password)

    } catch (err) {
      setError(
        typeof err.response?.data?.detail === 'string' ? err.response.data.detail : 'Unable to sign in. Please try again.'
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-brand-panel">
        <div className="brand-logo">
          <Boxes size={30} />
        </div>

        <h1>Inventory Tracker</h1>
        <p className="brand-subtitle">Smart Inventory Management System</p>

        <div className="brand-message">
          <h2>Manage your inventory with confidence.</h2>
          <p>
            Track stock, manage provisions, monitor transactions and
            keep your operations organized in one place.
          </p>
        </div>

        <p className="brand-footer">
          Inventory management made simple.
        </p>
      </div>

      <div className="login-form-panel">
        <div className="login-form-container">
          <div className="mobile-brand">
            <Boxes size={30} />
            <span>Inventory Tracker</span>
          </div>

          <div className="login-heading">
            <span className="welcome-label">WELCOME BACK</span>
            <h2>Staff Login</h2>
            <p>Enter your credentials to access your account.</p>
          </div>

          {error && (
            <div className="login-error" role="alert">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label htmlFor="email">Email Address</label>
              <input
                id="email"
                type="email"
                placeholder="Enter your email address"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="username"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="password">Password</label>

              <div className="password-wrapper">
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                />

                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={19} /> : <Eye size={19} />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              className="login-button"
              disabled={loading}
            >
              {loading ? (
                <>
                  <Loader2 className="spin" size={19} />
                  Signing in...
                </>
              ) : (
                'Sign In'
              )}
            </button>
          </form>

          <p className="login-security">
            Secure access for authorized staff only.
          </p>
        </div>
      </div>
    </div>
  )
}

export default Login
