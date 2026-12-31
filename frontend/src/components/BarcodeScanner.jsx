import PhoneScan from './PhoneScan'
import { useEffect, useRef, useState } from 'react'
import { ChevronDown, Smartphone, ScanBarcode } from 'lucide-react'

export default function BarcodeScanner({ onScan, disabled, label = 'Scan barcode', maxLength }) {
  const dialog = useRef(null)
  const phone = useRef(null)
  const trigger = useRef(null)
  const buffer = useRef('')
  const [open, setOpen] = useState(false)
  const [camera, setCamera] = useState(false)
  const video = useRef(null)
  const session = useRef(null)
  const [error, setError] = useState('')

  useEffect(() => () => session.current?.abort(), [])

  function close() {
    session.current?.abort()
    buffer.current = ''
    setCamera(false)
    dialog.current.close()
  }

  function accept(value) {
    if (!value || value.length > maxLength) return setError('Invalid barcode length.')
    setError('')
    onScan(value)
  }

  function readKey(event) {
    if (camera || event.ctrlKey || event.altKey || event.metaKey) return
    if (event.key === 'Enter' || event.key === 'Tab') {
      if (!buffer.current) return
      event.preventDefault()
      const code = buffer.current.trim()
      close()
      accept(code)
    } else if (event.key.length === 1) {
      event.preventDefault()
      buffer.current += event.key
    }
  }

  async function start() {
    setError('')
    const controller = new AbortController()
    session.current = controller
    const { signal } = controller
    setCamera(true)
    try {
      const { BrowserMultiFormatReader } = await import('@zxing/browser')
      if (signal.aborted) return
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' } },
      })
      const stop = () => stream.getTracks().forEach(track => track.stop())
      if (signal.aborted) return stop()
      signal.addEventListener('abort', stop)
      const controls = await new BrowserMultiFormatReader().decodeFromStream(stream, video.current, result => {
        if (!signal.aborted && result?.getText().trim()) {
          close()
          accept(result.getText().trim())
        }
      })
      if (signal.aborted) controls.stop()
      else signal.addEventListener('abort', () => controls.stop())
    } catch {
      if (signal.aborted) return
      close()
      setError('Camera unavailable. Check camera permissions and use HTTPS or localhost, or scan with your phone.')
    }
  }

  const choice = 'flex w-full items-center gap-3 px-4 py-3 text-left text-slate-800 hover:bg-blue-50 focus:bg-blue-50'
  return <div>
    <div className="relative inline-block" onBlur={event => {
      if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false)
    }} onKeyDown={event => {
      if (event.key === 'Escape' && open) {
        event.preventDefault()
        event.stopPropagation()
        setOpen(false)
        trigger.current.focus()
      }
    }}>
      <button type="button" disabled={disabled} ref={trigger} aria-expanded={open}
        onClick={event => {event.currentTarget.focus(); setOpen(!open)}}
        className="inline-flex items-center gap-2 rounded-lg bg-blue-800 px-4 py-3 text-white disabled:opacity-50">
        <ScanBarcode size={21}/> {label} <ChevronDown size={18} className={open ? 'rotate-180' : ''}/>
      </button>
      {open && <div className="absolute left-0 top-full z-30 mt-1 w-52 overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg"
        onMouseDown={event => event.preventDefault()}>
        <button type="button" className={choice} onClick={() => {
          setOpen(false)
          setError('')
          dialog.current.showModal()
          dialog.current.focus()
        }}><ScanBarcode size={19}/> Barcode reader</button>
        <button type="button" className={choice} onClick={() => {
          setOpen(false)
          setError('')
          phone.current.start()
        }}><Smartphone size={19}/> Phone</button>
      </div>}
    </div>
    <PhoneScan ref={phone} disabled={disabled} onScan={accept}/>
    {error && <p role="alert" className="text-amber-900">{error}</p>}
    <dialog ref={dialog} onCancel={close} onKeyDown={readKey} aria-label="Barcode reader"
      className="m-auto w-[min(94vw,500px)] rounded-xl p-5 backdrop:bg-black/70">
      <h2 className="font-bold mb-2">Barcode reader</h2>
      {camera ? <p>Hold the barcode steady in the centre of the frame.</p> :
        <p>Scan with your connected reader. If it does not send Enter automatically, press Enter after scanning.</p>}
      <video ref={video} muted playsInline hidden={!camera} className="w-full max-h-[60dvh] rounded-lg bg-black"/>
      <div className="mt-4 flex justify-between">
        {!camera && <button type="button" className="text-blue-800" onClick={start}>Use laptop camera</button>}
        <button type="button" onClick={close}>Cancel</button>
      </div>
    </dialog>
  </div>
}
