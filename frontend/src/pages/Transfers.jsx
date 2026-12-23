
import { useEffect, useState } from 'react'
import api from '../services/api'
import './Transfers.css'

function Transfers() {
  const [transfers, setTransfers] = useState([])
  const [batches, setBatches] = useState([])
  const [locations, setLocations] = useState([])

  const [batchId, setBatchId] = useState('')
  const [destinationId, setDestinationId] = useState('')
  const [quantity, setQuantity] = useState('')
  const [notes, setNotes] = useState('')

  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const loadData = async () => {
    setError('')

    try {
      const [transferRes, batchRes, locationRes] = await Promise.all([
        api.get('/api/transfers'),
        api.get('/api/batches'),
        api.get('/api/locations')
      ])

      setTransfers(transferRes.data || [])
      setBatches(batchRes.data || [])
      setLocations(locationRes.data || [])
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'Unable to load transfer records.'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const selectedBatch = batches.find(
    batch => String(batch.id) === String(batchId)
  )

  const availableBatches = batches.filter(batch =>
    batch.status === 'AVAILABLE' &&
    batch.quantity_remaining > 0
  )

  const destinationLocations = locations.filter(location =>
    location.is_active !== false &&
    String(location.id) !== String(selectedBatch?.location_id)
  )

  const dispatchTransfer = async (e) => {
    e.preventDefault()

    if (!selectedBatch) {
      setError('Please select an available batch.')
      return
    }

    if (Number(quantity) < 1 ||
        Number(quantity) > selectedBatch.quantity_remaining) {
      setError('Enter a valid quantity within the available stock.')
      return
    }

    setSaving(true)
    setError('')
    setMessage('')

    try {
      const response = await api.post('/api/transfers', {
        batch_id: Number(batchId),
        destination_location_id: Number(destinationId),
        quantity: Number(quantity),
        notes: notes.trim() || null
      })

      setMessage(
        `${response.data.message}. Reference: ${response.data.reference_number}`
      )

      setBatchId('')
      setDestinationId('')
      setQuantity('')
      setNotes('')

      await loadData()
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'Unable to dispatch stock.'
      )
    } finally {
      setSaving(false)
    }
  }

  const receiveTransfer = async (transfer) => {
    setSaving(true)
    setError('')
    setMessage('')

    try {
      const response = await api.post(
        `/api/transfers/${transfer.id}/receive`
      )

      setMessage(response.data.message)
      await loadData()
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'Unable to confirm transfer receipt.'
      )
    } finally {
      setSaving(false)
    }
  }

  const formatDate = value =>
    value ? new Date(value).toLocaleString() : '—'

  const statusClass = status =>
    `transfer-status ${status?.toLowerCase().replaceAll('_', '-')}`

  const inTransit = transfers.filter(
    transfer => transfer.status === 'IN_TRANSIT'
  ).length

  const completed = transfers.filter(
    transfer => transfer.status === 'COMPLETED'
  ).length

  return (
    <div className="transfers-page">
      <div className="transfers-header">
        <div>
          <span className="transfers-eyebrow">STOCK CONTROL</span>
          <h1>Stock Transfers</h1>
          <p>Dispatch stock between locations and confirm deliveries.</p>
        </div>

        <button className="transfers-refresh" onClick={loadData}>
          Refresh
        </button>
      </div>

      {message && <div className="transfer-success">{message}</div>}
      {error && <div className="transfer-error">{error}</div>}

      <div className="transfer-summary">
        <div className="transfer-stat">
          <span>Total Transfers</span>
          <strong>{transfers.length}</strong>
        </div>

        <div className="transfer-stat">
          <span>In Transit</span>
          <strong>{inTransit}</strong>
        </div>

        <div className="transfer-stat">
          <span>Completed</span>
          <strong>{completed}</strong>
        </div>
      </div>

      <section className="transfer-create-card">
        <div className="transfer-section-heading">
          <div>
            <h2>Dispatch Stock</h2>
            <p>Select an available batch and send it to another location.</p>
          </div>
        </div>

        <form className="transfer-form" onSubmit={dispatchTransfer}>
          <div className="transfer-form-grid">
            <div>
              <label>Available Batch</label>
              <select
                value={batchId}
                onChange={e => {
                  setBatchId(e.target.value)
                  setDestinationId('')
                  setQuantity('')
                }}
                required
              >
                <option value="">Select batch</option>
                {availableBatches.map(batch => (
                  <option key={batch.id} value={batch.id}>
                    {batch.item_name} — {batch.batch_number} ({batch.quantity_remaining} available)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label>Source Location</label>
              <input
                value={selectedBatch?.location_name || ''}
                placeholder="Select a batch first"
                readOnly
              />
            </div>

            <div>
              <label>Destination Location</label>
              <select
                value={destinationId}
                onChange={e => setDestinationId(e.target.value)}
                required
                disabled={!selectedBatch}
              >
                <option value="">Select destination</option>
                {destinationLocations.map(location => (
                  <option key={location.id} value={location.id}>
                    {location.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label>Transfer Quantity</label>
              <input
                type="number"
                min="1"
                max={selectedBatch?.quantity_remaining || undefined}
                value={quantity}
                onChange={e => setQuantity(e.target.value)}
                placeholder={
                  selectedBatch
                    ? `Maximum ${selectedBatch.quantity_remaining}`
                    : 'Enter quantity'
                }
                required
              />
            </div>
          </div>

          <div>
            <label>Transfer Notes</label>
            <textarea
              rows="3"
              value={notes}
              onChange={e => setNotes(e.target.value)}
              placeholder="Enter transfer reason or additional information..."
            />
          </div>

          <button
            className="transfer-submit"
            type="submit"
            disabled={saving || !selectedBatch}
          >
            {saving ? 'Processing...' : 'Dispatch Stock'}
          </button>

          {availableBatches.length === 0 && (
            <p className="transfer-warning">
              No available stock batches found.
            </p>
          )}
        </form>
      </section>

      <section className="transfer-list-section">
        <div className="transfer-section-heading">
          <div>
            <h2>Transfer History</h2>
            <p>Monitor dispatched stock and confirm received deliveries.</p>
          </div>

          <span className="transfer-record-count">
            {transfers.length} records
          </span>
        </div>

        {loading ? (
          <div className="transfer-empty">Loading transfers...</div>
        ) : transfers.length === 0 ? (
          <div className="transfer-empty">No stock transfers found.</div>
        ) : (
          <div className="transfer-list">
            {transfers.map(transfer => (
              <article className="transfer-card" key={transfer.id}>
                <div className="transfer-card-top">
                  <div>
                    <span className="transfer-reference">
                      {transfer.reference_number}
                    </span>
                    <h3>{transfer.item_name}</h3>
                    <p>
                      {transfer.source_location} → {transfer.destination_location}
                    </p>
                  </div>

                  <span className={statusClass(transfer.status)}>
                    {transfer.status.replaceAll('_', ' ')}
                  </span>
                </div>

                <div className="transfer-details-grid">
                  <div>
                    <span>Batch Number</span>
                    <strong>{transfer.batch_number}</strong>
                  </div>

                  <div>
                    <span>Quantity</span>
                    <strong>{transfer.quantity}</strong>
                  </div>

                  <div>
                    <span>Dispatched By</span>
                    <strong>{transfer.performed_by}</strong>
                  </div>

                  <div>
                    <span>Transfer Date</span>
                    <strong>{formatDate(transfer.created_at)}</strong>
                  </div>
                </div>

                {transfer.notes && (
                  <div className="transfer-notes">
                    <strong>Notes:</strong> {transfer.notes}
                  </div>
                )}

                {transfer.status === 'IN_TRANSIT' && (
                  <div className="transfer-actions">
                    <p>
                      Awaiting confirmation at {transfer.destination_location}.
                    </p>

                    <button
                      className="transfer-receive"
                      onClick={() => receiveTransfer(transfer)}
                      disabled={saving}
                    >
                      Confirm Receipt
                    </button>
                  </div>
                )}

                {transfer.status === 'COMPLETED' && (
                  <div className="transfer-completed">
                    Stock successfully received at destination.
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

export default Transfers
