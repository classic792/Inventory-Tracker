
import { useState } from 'react'
import api from '../services/api'

function SupervisorPinModal({ onVerified, onClose }) {
  const [supervisorId, setSupervisorId] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')

  const handleVerify = async (e) => {
    e.preventDefault()
    setError('')

    try {
      const response = await api.post('/api/auth/verify-supervisor-pin', {
        supervisor_id: Number(supervisorId),
        pin,
      })

      onVerified(response.data.supervisor_id)
    } catch (err) {
      setError(err.response?.data?.detail || 'PIN verification failed')
    }
  }

  return (
    <div className="modal-overlay">
      <form className="pin-modal" onSubmit={handleVerify}>
        <h2>Supervisor Approval</h2>
        <p>Enter the supervisor's ID and PIN.</p>

        <input
          type="number"
          placeholder="Supervisor ID"
          value={supervisorId}
          onChange={(e) => setSupervisorId(e.target.value)}
          required
        />

        <input
          type="password"
          placeholder="Supervisor PIN"
          value={pin}
          onChange={(e) => setPin(e.target.value)}
          required
        />

        {error && <p className="error">{error}</p>}

        <button type="submit">Verify PIN</button>
        <button type="button" onClick={onClose}>Cancel</button>
      </form>
    </div>
  )
}

export default SupervisorPinModal
