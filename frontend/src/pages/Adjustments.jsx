import { useEffect, useState } from 'react'
import { useAuth } from '../context/useAuth'
import api from '../services/api'
import SupervisorPinModal from '../components/SupervisorPinModal'
import './Adjustments.css'

function Adjustments() {
  const [batches, setBatches] = useState([])
  const [history, setHistory] = useState([])
  const [batchId, setBatchId] = useState('')
  const [type, setType] = useState('BLIND_CYCLE_COUNT')
  const [reason, setReason] = useState('')
  const [counted, setCounted] = useState('')
  const [notes, setNotes] = useState('')
  const [showPin, setShowPin] = useState(false)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const { can_approve_adjustments } = useAuth()
  const blind = type === 'BLIND_CYCLE_COUNT'
  const selectedBatch = batches.find(b => String(b.id) === String(batchId))

  const loadData = () => Promise.all([api.get('/api/batches'), api.get('/api/adjustments')])
    .then(([stock, records]) => {
      setBatches(stock.data)
      setHistory(records.data)
    }).catch(() => setError('Unable to load adjustment data.'))

  useEffect(() => {
    loadData()
  }, [])

  const submitAdjustment = async (supervisorId, supervisorPin) => {
    setSaving(true)
    setError('')
    setMessage('')

    try {
      const response = await api.post('/api/adjustments', {
        item_id: selectedBatch.item_id,
        location_id: selectedBatch.location_id,
        expected_quantity: selectedBatch.quantity_remaining,
        batch_id: Number(batchId),
        adjustment_type: type,
        reason_code: reason.trim(),
        counted_quantity: Number(counted),
        supervisor_id: supervisorId,
        supervisor_pin: supervisorPin,
        notes: notes.trim() || null
      })

      const { expected_quantity, counted_quantity, quantity_delta } = response.data
      setMessage(['Saved. Expected', expected_quantity, '· Counted', counted_quantity, '· Variance', quantity_delta].join(' '))
      setBatchId('')
      setCounted('')
      setReason('')
      setNotes('')
      await loadData()
    } catch (err) {
      const detail = err.response?.data?.detail
      setError(typeof detail === 'string' ? detail : detail?.message || 'Check your entries and try again.')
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
            if (can_approve_adjustments) submitAdjustment()
            else setShowPin(true)
          }}>
            <label>Select Inventory Batch</label>
            <select
              value={batchId}
              onChange={e => {
                setMessage('')
                setBatchId(e.target.value)
                setCounted('')
              }}
              required
            >
              <option value="">Choose a batch</option>
              {batches.filter(b => !['IN_TRANSIT','DEPLETED'].includes(b.status)).map(batch => (
                <option key={batch.id} value={batch.id}>
                  {batch.item_name} — {batch.batch_number} · {batch.location_name} · #{batch.id}
                </option>
              ))}
            </select>

            {selectedBatch && (
              <div className="adjustment-stock-info">
                {!blind && <div>
                  <span>Current stock</span>
                  <strong>
                    {selectedBatch.quantity_remaining} {selectedBatch.base_uom}
                  </strong>
                </div>}
                <div>
                  <span>Location</span>
                  <strong>{selectedBatch.location_name}</strong>
                </div>
              </div>
            )}

            <label>Adjustment Type</label>
            <select value={type} onChange={e => { setType(e.target.value); setBatchId(""); setCounted(""); setMessage("") }}>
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
              min="0" max="2147483647"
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
              {saving ? 'Saving...' : can_approve_adjustments ? 'Save adjustment' : 'Continue to Supervisor Approval'}
            </button>
          </form>
        </section>

        {(!blind || !batchId) && <section className="adjustment-history-card">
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
                  <strong>{batches.find(b => b.id === record.batch_id)?.item_name || 'Item #' + record.item_id}</strong>
                  <span className={record.quantity_delta < 0 ? 'delta-negative' : 'delta-positive'}>
                    {record.quantity_delta > 0 ? '+' : ''}{record.quantity_delta}
                  </span>
                </div>
                <p>{batches.find(b => b.id === record.batch_id)?.batch_number || 'Batch #' + record.batch_id} · {record.adjustment_type.replaceAll('_', ' ')}</p>
                <p>{record.reason_code}</p>
                <div className="adjustment-history-meta">
                  <span>Counted: {record.counted_quantity}</span>
                  <span>Approved by: #{record.approved_by_id}</span>
                </div>
                <small>{formatDate(record.created_at)}</small>
              </div>
            ))}
          </div>
        </section>}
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
