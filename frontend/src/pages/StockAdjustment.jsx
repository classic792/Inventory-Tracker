import { useEffect, useState } from 'react'
import { AlertCircle, ClipboardList, RefreshCw } from 'lucide-react'
import api from '../services/api'
import SupervisorPinModal from '../components/SupervisorPinModal'
import { useAuth } from '../context/useAuth'

const adjustmentTypes = [
  { value: 'DAMAGED', label: 'Damaged stock' },
  { value: 'EXPIRED_WRITE_OFF', label: 'Expired write-off' },
  { value: 'BLIND_CYCLE_COUNT', label: 'Blind cycle count' },
  { value: 'THEFT_SHRINKAGE', label: 'Theft / shrinkage' },
]

const initialForm = {
  item_id: '',
  batch_id: '',
  location_id: '',
  adjustment_type: 'DAMAGED',
  reason_code: '',
  expected_quantity: '',
  counted_quantity: '',
  notes: '',
}

export default function StockAdjustment() {
  const { user } = useAuth()

  const [form, setForm] = useState(initialForm)
  const [items, setItems] = useState([])
  const [locations, setLocations] = useState([])
  const [batches, setBatches] = useState([])
  const [showPinModal, setShowPinModal] = useState(false)
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    const loadOptions = async () => {
      try {
        const [itemResponse, locationResponse] = await Promise.all([
          api.get('/api/items'),
          api.get('/api/locations'),
        ])
        setItems(itemResponse.data)
        setLocations(locationResponse.data.filter((location) => location.is_active))
      } catch {
        setError('Unable to load items and locations.')
      }
    }

    loadOptions()
  }, [])

  useEffect(() => {
    const loadBatches = async () => {
      if (!form.item_id || !form.location_id) {
        setBatches([])
        return
      }

      try {
        const response = await api.get('/api/batches', {
          params: {
            item_id: form.item_id,
            location_id: form.location_id,
          },
        })

        setBatches(response.data.filter(
          (batch) => batch.status !== 'IN_TRANSIT' && batch.status !== 'DEPLETED'
        ))
      } catch {
        setError('Unable to load batches for this item and location.')
      }
    }

    loadBatches()
  }, [form.item_id, form.location_id])

  const updateField = (event) => {
    const { name, value } = event.target

    setForm((current) => ({
      ...current,
      [name]: value,
      ...(name === 'item_id' || name === 'location_id'
        ? { batch_id: '', expected_quantity: '' }
        : {}),
    }))

    setError('')
    setMessage('')
  }

  const selectBatch = (event) => {
    const batch = batches.find(
      (entry) => String(entry.id) === event.target.value
    )

    setForm((current) => ({
      ...current,
      batch_id: event.target.value,
      expected_quantity: batch ? String(batch.quantity_remaining) : '',
    }))

    setError('')
    setMessage('')
  }

  const submitAdjustment = async (approval = null) => {
    setLoading(true)
    setError('')
    setMessage('')

    try {
      const payload = {
        ...form,
        item_id: Number(form.item_id),
        batch_id: Number(form.batch_id),
        location_id: Number(form.location_id),
        expected_quantity: Number(form.expected_quantity),
        counted_quantity: Number(form.counted_quantity),
        supervisor_id: approval?.supervisorId ?? null,
        supervisor_pin: approval?.pin ?? null,
      }

      await api.post('/api/adjustments', payload)

      setMessage('Stock adjustment recorded successfully.')
      setForm(initialForm)
      setBatches([])
    } catch (err) {
      const detail = err.response?.data?.detail
      setError(
        typeof detail === 'string' ? detail : detail?.message ||
        'Unable to save the stock adjustment.'
      )
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setMessage('')

    if (!form.item_id || !form.location_id || !form.batch_id ||
        !form.reason_code.trim() || form.counted_quantity === '') {
      setError('Please complete all required fields.')
      return
    }

    if (Number(form.counted_quantity) < 0) {
      setError('Counted quantity cannot be negative.')
      return
    }

    if (!user?.can_approve_adjustments) {
      setShowPinModal(true)
      return
    }

    await submitAdjustment()
  }

  const handleSupervisorVerified = (supervisorId, pin) => {
    setShowPinModal(false)
    submitAdjustment({ supervisorId, pin })
  }

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div>
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-blue-100 p-3 text-blue-700">
            <ClipboardList size={25} />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Stock Adjustment
            </h1>
            <p className="text-sm text-slate-500">
              Record damaged, expired, missing or counted stock.
            </p>
          </div>
        </div>
      </div>

      {error && (
        <div className="flex gap-2 rounded-lg bg-red-50 p-4 text-sm text-red-700">
          <AlertCircle size={18} />
          {error}
        </div>
      )}

      {message && (
        <div className="rounded-lg bg-green-50 p-4 text-sm text-green-700">
          {message}
        </div>
      )}

      <form onSubmit={handleSubmit}
        className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-6">

        <div>
          <h2 className="font-semibold text-slate-900">Stock details</h2>
          <p className="text-sm text-slate-500">
            Select the item, location and batch to adjust.
          </p>
        </div>

        <div className="grid gap-5 md:grid-cols-2">
          <label className="space-y-2 text-sm font-medium text-slate-700">
            Item *
            <select name="item_id" value={form.item_id}
              onChange={updateField} required
              className="w-full rounded-lg border border-slate-300 p-3">
              <option value="">Select item</option>
              {items.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name} ({item.sku})
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-2 text-sm font-medium text-slate-700">
            Location *
            <select name="location_id" value={form.location_id}
              onChange={updateField} required
              className="w-full rounded-lg border border-slate-300 p-3">
              <option value="">Select location</option>
              {locations.map((location) => (
                <option key={location.id} value={location.id}>
                  {location.name}
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-2 text-sm font-medium text-slate-700 md:col-span-2">
            Batch *
            <select name="batch_id" value={form.batch_id}
              onChange={selectBatch} required
              disabled={!form.item_id || !form.location_id}
              className="w-full rounded-lg border border-slate-300 p-3 disabled:bg-slate-100">
              <option value="">Select batch</option>
              {batches.map((batch) => (
                <option key={batch.id} value={batch.id}>
                  {batch.batch_number} — Remaining: {batch.quantity_remaining}
                  {' '}— Expires: {batch.expiry_date}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="border-t border-slate-100 pt-5">
          <h2 className="font-semibold text-slate-900">Adjustment information</h2>
        </div>

        <div className="grid gap-5 md:grid-cols-2">
          <label className="space-y-2 text-sm font-medium text-slate-700">
            Adjustment type *
            <select name="adjustment_type" value={form.adjustment_type}
              onChange={updateField}
              className="w-full rounded-lg border border-slate-300 p-3">
              {adjustmentTypes.map((type) => (
                <option key={type.value} value={type.value}>
                  {type.label}
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-2 text-sm font-medium text-slate-700">
            Reason code *
            <input name="reason_code" value={form.reason_code}
              onChange={updateField} required maxLength={80}
              placeholder="e.g. DAMAGED_PACKAGING"
              className="w-full rounded-lg border border-slate-300 p-3" />
          </label>

          <label className="space-y-2 text-sm font-medium text-slate-700">
            Expected quantity
            <input value={form.expected_quantity} readOnly
              className="w-full rounded-lg border border-slate-200 bg-slate-50 p-3" />
          </label>

          <label className="space-y-2 text-sm font-medium text-slate-700">
            Counted quantity *
            <input type="number" min="0" step="1"
              name="counted_quantity" value={form.counted_quantity}
              onChange={updateField} required
              className="w-full rounded-lg border border-slate-300 p-3" />
          </label>

          <label className="space-y-2 text-sm font-medium text-slate-700 md:col-span-2">
            Notes
            <textarea name="notes" value={form.notes}
              onChange={updateField} rows={3}
              placeholder="Add supporting details..."
              className="w-full rounded-lg border border-slate-300 p-3" />
          </label>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-5">
          <p className="text-xs text-slate-500">
            {user?.can_approve_adjustments
              ? 'Your account can approve this adjustment.'
              : 'Supervisor approval is required before submission.'}
          </p>

          <button type="submit" disabled={loading}
            className="flex items-center gap-2 rounded-lg bg-blue-700 px-5 py-3 font-medium text-white hover:bg-blue-800 disabled:opacity-50">
            {loading ? <RefreshCw size={17} className="animate-spin" /> : null}
            {loading ? 'Submitting...' : 'Submit adjustment'}
          </button>
        </div>
      </form>

      {showPinModal && (
        <SupervisorPinModal
          onVerified={handleSupervisorVerified}
          onClose={() => {
            setShowPinModal(false)
          }}
        />
      )}
    </div>
  )
}
