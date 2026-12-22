import { useEffect, useRef, useState } from 'react'
import { ShieldCheck, X, LoaderCircle } from 'lucide-react'
import api from '../services/api'

export default function SupervisorPinModal({
  onVerified,
  onClose,
}) {
  const [supervisorId, setSupervisorId] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const dialog = useRef(null)

  useEffect(() => {
    const element = dialog.current
    element.showModal()
    return () => element.close()
  }, [])

  const handleVerify = async (event) => {
    event.preventDefault()

    setError('')

    if (!supervisorId || !pin) {
      setError('Please enter the supervisor ID and PIN.')
      return
    }

    try {
      setLoading(true)

      const response = await api.post(
        '/api/auth/verify-supervisor-pin',
        {
          supervisor_id: Number(supervisorId),
          pin,
        }
      )

      const id = response.data.supervisor_id
      if (!Number.isSafeInteger(id) || id <= 0) throw new Error('Missing supervisor ID')
      // The adjustment endpoint independently validates both credentials.
      if (dialog.current?.open) onVerified(id, pin)
    } catch (err) {
      setPin('')
      const detail = err.response?.data?.detail
      setError(
        typeof detail === 'string' ? detail :
        'Unable to verify supervisor PIN. Please try again.'
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <dialog ref={dialog} aria-labelledby="approval-title"
      onCancel={event => {
        event.preventDefault()
        if (!loading) onClose()
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-xl backdrop:bg-black/50">
      <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">

        <div className="flex items-center justify-between mb-5">
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-blue-50 p-3 text-[#142B4A]">
              <ShieldCheck size={24} />
            </div>

            <div>
              <h2 id="approval-title" className="text-lg font-bold text-slate-800">
                Supervisor Approval
              </h2>

              <p className="text-sm text-slate-500">
                Verification required
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={loading}
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
            aria-label="Close modal"
          >
            <X size={20} />
          </button>
        </div>

        <p className="text-sm text-slate-600 mb-5">
          This action requires approval from an authorized supervisor.
          Enter the supervisor's ID and PIN to continue.
        </p>

        <form onSubmit={handleVerify} className="space-y-4">

          <div>
            <label htmlFor="approval-number" className="block text-sm font-medium text-slate-700 mb-1">
              Supervisor ID
            </label>

            <input
              id="approval-number" disabled={loading}
              type="number"
              min="1"
              value={supervisorId}
              onChange={(event) => setSupervisorId(event.target.value)}
              placeholder="Enter supervisor ID"
              required
              className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-[#142B4A] focus:ring-2 focus:ring-blue-100"
            />
          </div>

          <div>
            <label htmlFor="approval-password" className="block text-sm font-medium text-slate-700 mb-1">
              Supervisor PIN
            </label>

            <input
              id="approval-password" disabled={loading}
              type="password" maxLength={64} autoComplete="off"
              value={pin}
              onChange={(event) => setPin(event.target.value)}
              placeholder="Enter supervisor PIN"
              required
              className="w-full rounded-lg border border-slate-300 px-4 py-3 outline-none focus:border-[#142B4A] focus:ring-2 focus:ring-blue-100"
            />
          </div>

          {error && (
            <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
              {error}
            </p>
          )}

          <div className="flex gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={loading}
              className="flex-1 rounded-lg border border-slate-300 px-4 py-3 text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              Cancel
            </button>

            <button
              type="submit"
              disabled={loading}
              className="flex-1 flex items-center justify-center gap-2 rounded-lg bg-[#142B4A] px-4 py-3 font-semibold text-white hover:bg-[#1d3c63] disabled:opacity-50"
            >
              {loading ? (
                <>
                  <LoaderCircle size={18} className="animate-spin" />
                  Verifying...
                </>
              ) : (
                'Verify PIN'
              )}
            </button>
          </div>

        </form>
      </div>
    </dialog>
  )
}
