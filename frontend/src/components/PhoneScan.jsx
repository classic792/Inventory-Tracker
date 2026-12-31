import { scannerRequest, disconnectScanner } from '../services/scanner'
import BarcodeCrop from './BarcodeCrop'
import { useEffect, useImperativeHandle, useRef, useState } from 'react'

export default function PhoneScan({ ref, onScan, onPhoto, disabled, photoLabel }) {
  const [photo, setPhoto] = useState(null)
  const [pair, setPair] = useState(null)
  const [error, setError] = useState('')
  const dialog = useRef(null)
  const session = useRef(null)
  useEffect(() => () => session.current?.abort(), [])
  useImperativeHandle(ref, () => ({ start }))
  if (!import.meta.env.DEV && onPhoto) return null

  function close() {
    session.current?.abort()
    dialog.current?.close()
    setPair(null)
    setPhoto(null)
  }

  async function start() {
    const job = new AbortController()
    session.current = job
    const id = crypto.randomUUID()
    const request = path => scannerRequest(path,id,!!onPhoto)
    job.approve = async () => {
      try {
        const result = await request('approve')
        if (!result.ok) throw Error()
        window.dispatchEvent(new Event('scanner:on'))
      } catch { setError('Approval failed. Cancel and reconnect.') }
    }
    job.signal.addEventListener('abort', () => request('cancel').catch(() => {}))
    setError('')
    dialog.current.showModal()
    if (!import.meta.env.DEV) return
    try {
      const response = await request('start')
      if (job.signal.aborted) {
        if (response.ok) await request('cancel')
        return
      }
      if (!response.ok) throw new Error(await response.text())
      const connection = await response.json()
      if (!job.signal.aborted) setPair(connection)
      while (!job.signal.aborted) {
        await new Promise(resolve => setTimeout(resolve, 800))
        if (job.signal.aborted) return
        const result = await request('poll')
        if (result.ok && result.headers.get('content-type') === 'application/json') {
          const status = await result.json()
          if (!job.signal.aborted) setPair(previous => ({...previous,...status}))
          continue
        }
        if (!result.ok) throw new Error('Phone disconnected or pairing expired. Cancel and start again.')
        const file = new File([await result.blob()], 'phone.jpg', { type:'image/jpeg' })
        if (job.signal.aborted) return
        if (onPhoto) onPhoto(file)
        else {
          setPair(null)
          setPhoto(file)
          session.current = null
        }
        break
      }
    } catch (err) {
      if (!job.signal.aborted) {
        setPair(null)
        setError(err.message)
        if (!onPhoto) {
          session.current = null
          job.abort()
        }
      }
    } finally {
      if (session.current === job) close()
    }
  }

  return <div>
    {onPhoto && <button type="button" disabled={disabled} onClick={start} className="rounded-lg border border-blue-300 px-3 py-2 text-blue-800">
      {photoLabel || 'Scan dates with phone'}
    </button>}
    {onPhoto && error && <p role="alert">{error}</p>}
    <dialog ref={dialog} onCancel={close} aria-label={photo ? 'Crop barcode' : 'Connect phone'} className="m-auto w-[min(94vw,440px)] rounded-xl p-5 backdrop:bg-black/70">
      {photo ? <BarcodeCrop file={photo} accept={code => {close(); onScan(code.trim())}}/> : <>
      <h2 className="text-lg font-bold">{pair?.approved ? 'Mobile scanner paired' : 'Connect your phone'}</h2>
      {error ? <p role="alert">{error}</p> : pair?.approved ? <div className="space-y-3">
        <p role="status">{pair.online ? pair.device + ' connected' : 'Open the scanner tab on your phone.'}</p>
        <p>{onPhoto ? 'Photograph the batch label and dates.' : 'Photograph one barcode.'}</p>
        <button type="button" className="text-red-800" onClick={() => {disconnectScanner(); close()}}>Disconnect</button>
      </div> : pair?.pin ? <div className="space-y-3">
        <p>Approve only if your {pair.device} shows this same code.</p>
        <strong className="block text-3xl tracking-widest">{pair.pin}</strong>
        <button type="button" className="rounded-lg bg-blue-800 px-4 py-2 text-white"
          onClick={event => {event.currentTarget.disabled = true; session.current?.approve()}}>Approve phone</button>
      </div> : pair ? <>
        <p>Scan within two minutes on the same Wi-Fi. Keep the phone tab open for more scans.</p>
        <img className="mx-auto max-w-full" src={pair.qr} alt="One-time phone connection"/>
        <p className="text-sm">Local address {pair.url}</p>
        <details className="my-2 text-sm">
          <summary>Local certificate details</summary>
          <p>Only use this on trusted Wi-Fi. If Safari warns about the certificate, verify its SHA-256 fingerprint before proceeding.</p>
          <code className="break-all">{pair.fingerprint}</code>
        </details>
      </> : <p role="status">Processing…</p>}
      </>}
      <button type="button" className="mt-3 text-blue-800" onClick={close}>{pair?.pin && !pair.approved ? 'Reject' : 'Cancel'}</button>
    </dialog>
  </div>
}
