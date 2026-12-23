
import { useEffect, useState } from 'react'
import api from '../services/api'
import SupervisorPinModal from '../components/SupervisorPinModal'
import './Requests.css'

function Requests() {
  const [requests, setRequests] = useState([])
  const [items, setItems] = useState([])
  const [locations, setLocations] = useState([])
  const [batches, setBatches] = useState([])

  const [itemId, setItemId] = useState('')
  const [sourceId, setSourceId] = useState('')
  const [destinationId, setDestinationId] = useState('')
  const [quantity, setQuantity] = useState('')
  const [reason, setReason] = useState('')

  const [issueBatches, setIssueBatches] = useState({})
  const [issueQuantities, setIssueQuantities] = useState({})
  const [approvalQuantity, setApprovalQuantity] = useState({})

  const [pendingReview, setPendingReview] = useState(null)
  const [saving, setSaving] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const loadData = async () => {
    setError('')

    try {
      const [requestRes, itemRes, locationRes, batchRes] =
        await Promise.all([
          api.get('/api/requests'),
          api.get('/api/items'),
          api.get('/api/locations'),
          api.get('/api/batches')
        ])

      setRequests(requestRes.data || [])
      setItems(itemRes.data || [])
      setLocations(locationRes.data || [])
      setBatches(batchRes.data || [])
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'Unable to load requests. Please refresh and try again.'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const submitRequest = async (e) => {
    e.preventDefault()
    setSaving(true)
    setError('')
    setMessage('')

    try {
      const response = await api.post('/api/requests', {
        item_id: Number(itemId),
        source_location_id: Number(sourceId),
        destination_location_id: Number(destinationId),
        requested_quantity: Number(quantity),
        reason: reason.trim()
      })

      setMessage(response.data.message)
      setItemId('')
      setSourceId('')
      setDestinationId('')
      setQuantity('')
      setReason('')
      await loadData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Request submission failed.')
    } finally {
      setSaving(false)
    }
  }

  const startReview = (request, action) => {
    setApprovalQuantity(prev => ({
      ...prev,
      [request.id]: request.requested_quantity
    }))

    setPendingReview({ request, action })
  }

  const reviewRequest = async (supervisorId, pin) => {
    const { request, action } = pendingReview

    setSaving(true)
    setError('')
    setMessage('')
    setPendingReview(null)

    try {
      const response = await api.patch(
        `/api/requests/${request.id}/review`,
        {
          action,
          supervisor_id: supervisorId,
          supervisor_pin: pin,
          approved_quantity: action === 'approve'
            ? Number(approvalQuantity[request.id] || request.requested_quantity)
            : null,
          notes: null
        }
      )

      setMessage(response.data.message)
      await loadData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Request review failed.')
    } finally {
      setSaving(false)
    }
  }

  const fulfillRequest = async (request) => {
    const batchId = issueBatches[request.id]
    const issueQuantity = Number(issueQuantities[request.id])

    if (!batchId || !issueQuantity || issueQuantity < 1) {
      setError('Select a batch and enter a valid issue quantity.')
      return
    }

    setSaving(true)
    setError('')
    setMessage('')

    try {
      const response = await api.post(
        `/api/requests/${request.id}/fulfill`,
        {
          batch_id: Number(batchId),
          quantity: issueQuantity
        }
      )

      setMessage(
        `${response.data.message}. Transaction: ${response.data.transaction_reference}`
      )

      setIssueQuantities(prev => ({
        ...prev,
        [request.id]: ''
      }))

      await loadData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Stock issuing failed.')
    } finally {
      setSaving(false)
    }
  }

  const confirmCollection = async (requestId, fulfillmentId) => {
    setSaving(true)
    setError('')
    setMessage('')

    try {
      const response = await api.post(
        `/api/requests/${requestId}/fulfillments/${fulfillmentId}/confirm`
      )

      setMessage(response.data.message)
      await loadData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Collection confirmation failed.')
    } finally {
      setSaving(false)
    }
  }

  const formatDate = value =>
    value ? new Date(value).toLocaleString() : '—'

  const availableBatches = (request) =>
    batches.filter(batch =>
      batch.item_id === request.item_id &&
      batch.location_id === locations.find(
        location => location.name === request.source_location
      )?.id &&
      batch.status === 'AVAILABLE' &&
      batch.quantity_remaining > 0
    )

  const statusClass = status =>
    `request-status ${status?.toLowerCase().replaceAll('_', '-')}`

  return (
    <div className="requests-page">
      <div className="requests-header">
        <div>
          <span className="requests-eyebrow">STOCK CONTROL</span>
          <h1>Request Management</h1>
          <p>Submit, review and fulfil departmental stock requests.</p>
        </div>

        <button className="requests-refresh" onClick={loadData}>
          Refresh
        </button>
      </div>

      {message && <div className="request-success">{message}</div>}
      {error && <div className="request-error">{error}</div>}

      <div className="request-summary">
        <div className="request-stat">
          <span>Total Requests</span>
          <strong>{requests.length}</strong>
        </div>
        <div className="request-stat">
          <span>Pending</span>
          <strong>{requests.filter(r => r.status === 'PENDING').length}</strong>
        </div>
        <div className="request-stat">
          <span>Approved</span>
          <strong>{requests.filter(r =>
            ['APPROVED', 'PARTIALLY_FULFILLED'].includes(r.status)
          ).length}</strong>
        </div>
        <div className="request-stat">
          <span>Fulfilled</span>
          <strong>{requests.filter(r => r.status === 'FULFILLED').length}</strong>
        </div>
      </div>

      <section className="request-create-card">
        <div className="request-section-heading">
          <div>
            <h2>Create Stock Request</h2>
            <p>Request inventory from the main store for your department.</p>
          </div>
        </div>

        <form className="request-form" onSubmit={submitRequest}>
          <div className="request-form-grid">
            <div>
              <label>Item</label>
              <select
                value={itemId}
                onChange={e => setItemId(e.target.value)}
                required
              >
                <option value="">Select item</option>
                {items.filter(item => item.is_active !== false).map(item => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label>Source Location</label>
              <select
                value={sourceId}
                onChange={e => setSourceId(e.target.value)}
                required
              >
                <option value="">Select source</option>
                {locations.filter(location => location.is_active !== false).map(location => (
                  <option key={location.id} value={location.id}>
                    {location.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label>Destination Department</label>
              <select
                value={destinationId}
                onChange={e => setDestinationId(e.target.value)}
                required
              >
                <option value="">Select destination</option>
                {locations.filter(location => location.is_active !== false).map(location => (
                  <option key={location.id} value={location.id}>
                    {location.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label>Quantity Required</label>
              <input
                type="number"
                min="1"
                value={quantity}
                onChange={e => setQuantity(e.target.value)}
                placeholder="Enter quantity"
                required
              />
            </div>
          </div>

          <div>
            <label>Reason for Request</label>
            <textarea
              rows="3"
              value={reason}
              onChange={e => setReason(e.target.value)}
              placeholder="Explain why this stock is needed..."
              required
            />
          </div>

          <button className="request-submit" type="submit" disabled={saving}>
            {saving ? 'Processing...' : 'Submit Stock Request'}
          </button>
        </form>
      </section>

      <section className="request-list-section">
        <div className="request-section-heading">
          <div>
            <h2>Request History</h2>
            <p>Review requests and track stock fulfilment.</p>
          </div>
          <span className="request-record-count">
            {requests.length} records
          </span>
        </div>

        {loading ? (
          <div className="request-empty">Loading requests...</div>
        ) : requests.length === 0 ? (
          <div className="request-empty">No stock requests found.</div>
        ) : (
          <div className="request-list">
            {requests.map(request => {
              const batchesForRequest = availableBatches(request)

              return (
                <article className="request-card" key={request.id}>
                  <div className="request-card-top">
                    <div>
                      <span className="request-reference">
                        {request.reference_number}
                      </span>
                      <h3>{request.item_name}</h3>
                      <p>
                        {request.source_location} → {request.destination_location}
                      </p>
                    </div>

                    <span className={statusClass(request.status)}>
                      {request.status.replaceAll('_', ' ')}
                    </span>
                  </div>

                  <div className="request-details-grid">
                    <div>
                      <span>Requested</span>
                      <strong>{request.requested_quantity}</strong>
                    </div>
                    <div>
                      <span>Approved</span>
                      <strong>{request.approved_quantity ?? '—'}</strong>
                    </div>
                    <div>
                      <span>Issued</span>
                      <strong>{request.fulfilled_quantity}</strong>
                    </div>
                    <div>
                      <span>Remaining</span>
                      <strong>{request.remaining_quantity}</strong>
                    </div>
                  </div>

                  <div className="request-reason">
                    <strong>Reason:</strong> {request.reason}
                  </div>

                  <div className="request-meta">
                    <span>Requested by: {request.requester}</span>
                    <span>Created: {formatDate(request.created_at)}</span>
                    {request.approved_by && (
                      <span>Reviewed by: {request.approved_by}</span>
                    )}
                  </div>

                  {request.status === 'PENDING' && (
                    <div className="request-actions">
                      <div className="request-approval-quantity">
                        <label>Approve Quantity</label>
                        <input
                          type="number"
                          min="1"
                          max={request.requested_quantity}
                          value={approvalQuantity[request.id] ?? request.requested_quantity}
                          onChange={e => setApprovalQuantity(prev => ({
                            ...prev,
                            [request.id]: e.target.value
                          }))}
                        />
                      </div>

                      <button
                        className="request-approve"
                        onClick={() => startReview(request, 'approve')}
                        disabled={saving}
                      >
                        Approve
                      </button>

                      <button
                        className="request-reject"
                        onClick={() => startReview(request, 'reject')}
                        disabled={saving}
                      >
                        Reject
                      </button>
                    </div>
                  )}

                  {['APPROVED', 'PARTIALLY_FULFILLED'].includes(request.status) && (
                    <div className="request-fulfil-panel">
                      <h4>Issue Stock</h4>

                      <div className="request-issue-grid">
                        <div>
                          <label>Available Batch</label>
                          <select
                            value={issueBatches[request.id] || ''}
                            onChange={e => setIssueBatches(prev => ({
                              ...prev,
                              [request.id]: e.target.value
                            }))}
                          >
                            <option value="">Select batch</option>
                            {batchesForRequest.map(batch => (
                              <option key={batch.id} value={batch.id}>
                                {batch.batch_number} — {batch.quantity_remaining} available
                              </option>
                            ))}
                          </select>
                        </div>

                        <div>
                          <label>Issue Quantity</label>
                          <input
                            type="number"
                            min="1"
                            max={request.remaining_quantity}
                            value={issueQuantities[request.id] || ''}
                            onChange={e => setIssueQuantities(prev => ({
                              ...prev,
                              [request.id]: e.target.value
                            }))}
                            placeholder={`Max ${request.remaining_quantity}`}
                          />
                        </div>
                      </div>

                      <button
                        className="request-issue-button"
                        onClick={() => fulfillRequest(request)}
                        disabled={saving || batchesForRequest.length === 0}
                      >
                        Issue Stock
                      </button>

                      {batchesForRequest.length === 0 && (
                        <p className="request-warning">
                          No available batch found at the source location.
                        </p>
                      )}
                    </div>
                  )}

                  {request.fulfillments?.length > 0 && (
                    <div className="request-fulfilments">
                      <h4>Fulfilment Records</h4>

                      {request.fulfillments.map(fulfillment => (
                        <div className="request-fulfilment-row" key={fulfillment.id}>
                          <div>
                            <strong>
                              {fulfillment.quantity_issued} units issued
                            </strong>
                            <span>
                              Issued by {fulfillment.issued_by} · {formatDate(fulfillment.created_at)}
                            </span>
                            <span>
                              {fulfillment.received_by
                                ? `Collected by ${fulfillment.received_by}`
                                : 'Collection not yet confirmed'}
                            </span>
                          </div>

                          {!fulfillment.received_by && (
                            <button
                              className="request-confirm"
                              onClick={() => confirmCollection(request.id, fulfillment.id)}
                              disabled={saving}
                            >
                              Confirm Collection
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </article>
              )
            })}
          </div>
        )}
      </section>

      {pendingReview && (
        <SupervisorPinModal
          onVerified={reviewRequest}
          onClose={() => setPendingReview(null)}
        />
      )}
    </div>
  )
}

export default Requests
