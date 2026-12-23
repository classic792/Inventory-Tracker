
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)

    try {
      await login(email, password)
      navigate('/')
    } catch (err) {
      setError(err.response?.data?.detail || 'Invalid email or password.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-card">

        <section className="login-brand">

          <div className="brand-lockup">
            <div className="brand-icon">
              <svg viewBox="0 0 48 48" fill="none">
                <path d="M6 17L24 7L42 17V38H6V17Z"
                  stroke="currentColor" strokeWidth="3"
                  strokeLinejoin="round" />
                <path d="M6 17L24 27L42 17M24 27V38"
                  stroke="currentColor" strokeWidth="3"
                  strokeLinejoin="round" />
                <path d="M15 12L33 22"
                  stroke="currentColor" strokeWidth="2" />
              </svg>
            </div>

            <div className="brand-name">
              <strong>StockFlow</strong>
              <span>INVENTORY MANAGEMENT</span>
            </div>
          </div>

          <div className="brand-content">
            <p className="brand-label">SMART INVENTORY. BETTER CONTROL.</p>

            <h1>Your inventory, under control.</h1>

            <p className="brand-description">
              Manage stock, track movements, monitor requests and
              keep your entire inventory operation organized
              from one powerful workspace.
            </p>

            <div className="brand-features">
              <div className="brand-feature">
                <span>✓</span>
                Real-time stock visibility
              </div>
              <div className="brand-feature">
                <span>✓</span>
                Smarter inventory tracking
              </div>
              <div className="brand-feature">
                <span>✓</span>
                Controlled stock operations
              </div>
            </div>
          </div>

          <div className="brand-footer">
            STOCKFLOW <span>•</span> SMART. SECURE. ORGANIZED.
          </div>
        </section>

        <section className="login-section">
          <div className="login-heading">
            <p className="welcome-text">WELCOME BACK</p>
            <h2>Sign in to your account</h2>
            <p>Enter your details to access your workspace.</p>
          </div>

          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label htmlFor="email">Email address</label>
              <input
                id="email"
                type="email"
                placeholder="Enter your email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="password">Password</label>
              <input
                id="password"
                type="password"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            {error && <p className="login-error">{error}</p>}

            <button
              className="login-button"
              type="submit"
              disabled={submitting}
            >
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <p className="login-security">
            Secure access for authorized personnel only.
          </p>
        </section>

      </div>
    </div>
  )
}

export default Login
