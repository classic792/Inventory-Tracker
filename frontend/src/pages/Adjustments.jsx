import { useEffect, useState } from 'react'
import api from '../services/api'
import SupervisorPinModal from '../components/SupervisorPinModal'
import './Adjustments.css'

function Adjustments() {
  const [batches, setBatches] = useState([])
  const [history, setHistory] = useState([])
  const [batchId, setBatchId] = useState('')
  const [type, setType] = useState('DAMAGED')
  const [reason, setReason] = useState('')
  const [counted, setCounted] = useState('')
  const [notes, setNotes] = useState('')
  const [showPin, setShowPin] = useState(false)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const selectedBatch = batches.find(b => String(b.id) === String(batchId))

  const loadData = async () => {
    try {
      const [batchResponse, historyResponse] = await Promise.all([
        api.get('/api/batches'),
        api.get('/api/adjustments')
      ])
      setBatches(batchResponse.data || [])
      setHistory(historyResponse.data || [])
    } catch (err) {
      setError(err.response?.data?.detail || 'Unable to load adjustment data.')
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const submitAdjustment = async (supervisorId, supervisorPin) => {
    setSaving(true)
    setError('')
    setMessage('')

    try {
      const response = await api.post('/api/adjustments', {
        batch_id: Number(batchId),
        adjustment_type: type,
        reason_code: reason.trim(),
        counted_quantity: Number(counted),
        supervisor_id: supervisorId,
        supervisor_pin: supervisorPin,
        notes: notes.trim() || null
      })

      setMessage(
        `${response.data.message}. Stock changed by ${response.data.quantity_delta}.`
      )
      setBatchId('')
      setCounted('')
      setReason('')
      setNotes('')
      await loadData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Adjustment could not be saved.')
    } finally {
      setSaving(false)
    }
  }

  const handleApproval = (supervisorId, pin) => {
    setShowPin(false)
    submitAdjustment(supervisorId, pin)
  }

  const formatDate = value =>
    value ? new Date(value).toLocaleString() : '—'

  return (
    <div className="adjustments-page">
      <div className="adjustments-header">
        <div>
          <span className="adjustments-eyebrow">STOCK CONTROL</span>
          <h1>Stock Adjustments</h1>
          <p>Correct inventory discrepancies with supervisor approval.</p>
        </div>
        <button className="adjustments-refresh" onClick={loadData}>
          Refresh
        </button>
      </div>

      {message && <div className="adjustment-success">{message}</div>}
      {error && <div className="adjustment-error">{error}</div>}

      <div className="adjustment-layout">
        <section className="adjustment-form-card">
          <h2>Record an Adjustment</h2>
          <p className="adjustment-description">
            Enter the actual quantity available in the selected batch.
          </p>

          <form onSubmit={e => {
            e.preventDefault()
            setError('')
            setMessage('')
            setShowPin(true)
          }}>
            <label>Select Inventory Batch</label>
            <select
              value={batchId}
              onChange={e => {
                setBatchId(e.target.value)
                setCounted('')
              }}
              required
            >
              <option value="">Choose a batch</option>
              {batches.map(batch => (
                <option key={batch.id} value={batch.id}>
                  {batch.item_name} — {batch.batch_number}
                </option>
              ))}
            </select>

            {selectedBatch && (
              <div className="adjustment-stock-info">
                <div>
                  <span>Current stock</span>
                  <strong>
                    {selectedBatch.quantity_remaining} {selectedBatch.base_uom}
                  </strong>
                </div>
                <div>
                  <span>Location</span>
                  <strong>{selectedBatch.location_name}</strong>
                </div>
              </div>
            )}

            <label>Adjustment Type</label>
            <select value={type} onChange={e => setType(e.target.value)}>
              <option value="DAMAGED">Damaged Stock</option>
              <option value="EXPIRED_WRITE_OFF">Expired Write-off</option>
              <option value="BLIND_CYCLE_COUNT">Blind Cycle Count</option>
              <option value="THEFT_SHRINKAGE">Theft / Shrinkage</option>
            </select>

            <label>Reason / Reference</label>
            <input
              value={reason}
              onChange={e => setReason(e.target.value)}
              placeholder="e.g. Damaged during handling"
              maxLength={80}
              required
            />

            <label>Physically Counted Quantity</label>
            <input
              type="number"
              min="0"
              value={counted}
              onChange={e => setCounted(e.target.value)}
              placeholder="Enter actual quantity"
              required
            />

            <label>Additional Notes</label>
            <textarea
              value={notes}
              onChange={e => setNotes(e.target.value)}
              placeholder="Add details (optional)"
              rows="3"
            />

            <button
              className="adjustment-submit"
              type="submit"
              disabled={!selectedBatch || counted === '' || !reason.trim() || saving}
            >
              {saving ? 'Saving...' : 'Continue to Supervisor Approval'}
            </button>
          </form>
        </section>

        <section className="adjustment-history-card">
          <div className="adjustment-history-heading">
            <div>
              <h2>Adjustment History</h2>
              <p>Previously recorded stock corrections.</p>
            </div>
            <span>{history.length} records</span>
          </div>

          <div className="adjustment-history-list">
            {history.length === 0 ? (
              <div className="adjustment-empty">No adjustments recorded yet.</div>
            ) : history.map(record => (
              <div className="adjustment-history-item" key={record.id}>
                <div className="adjustment-history-top">
                  <strong>{record.item_name}</strong>
                  <span className={record.quantity_delta < 0 ? 'delta-negative' : 'delta-positive'}>
                    {record.quantity_delta > 0 ? '+' : ''}{record.quantity_delta}
                  </span>
                </div>
                <p>{record.batch_number} · {record.adjustment_type.replaceAll('_', ' ')}</p>
                <p>{record.reason_code}</p>
                <div className="adjustment-history-meta">
                  <span>Counted: {record.counted_quantity}</span>
                  <span>Approved by: {record.approved_by}</span>
                </div>
                <small>{formatDate(record.created_at)}</small>
              </div>
            ))}
          </div>
        </section>
      </div>

      {showPin && (
        <SupervisorPinModal
          onVerified={handleApproval}
          onClose={() => setShowPin(false)}
        />
      )}
    </div>
  )
}

export default Adjustments
