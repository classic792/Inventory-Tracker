import { useEffect, useRef, useState } from 'react'
import api from '../services/api'

function stopCamera(video) {
  video.srcObject?.getTracks().forEach(track => track.stop())
  video.srcObject = null
}

export default function ExpiryPhoto({ line, update }) {
  const [error, setError] = useState('')
  const [reading, setReading] = useState(false)
  const image = useRef(null)
  const job = useRef(null)
  const [crop, setCrop] = useState(null)
  const origin = useRef(null)
  useEffect(() => () => job.current?.abort(), [])
  useEffect(() => {
    if (!line.file) return
    const url = URL.createObjectURL(line.file)
    image.current.src = url
    return () => URL.revokeObjectURL(url)
  }, [line.file])
  const [ready, setReady] = useState(false)
  const dialog = useRef(null)
  const video = useRef(null)
  const request = useRef(0)

  useEffect(() => {
    const preview = video.current
    const session = request
    return () => {
      session.current++
      stopCamera(preview)
    }
  }, [])

  function closeCamera() {
    request.current++
    stopCamera(video.current)
    dialog.current.close()
    setReady(false)
  }

  async function openCamera() {
    setError('')
    if (!window.isSecureContext) {
      setError('Camera access requires HTTPS or localhost. You can still upload a photo.')
      return
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setError('Camera access is unavailable in this browser. Use Upload photo instead.')
      return
    }

    const id = ++request.current
    dialog.current.showModal()
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 } },
        audio: false,
      })
      if (id !== request.current) {
        stream.getTracks().forEach(track => track.stop())
        return
      }
      const preview = video.current
      preview.srcObject = stream
      stream.getVideoTracks()[0].onended = () => {
        if (id !== request.current) return
        closeCamera()
        setError('Camera disconnected. Reconnect it or upload a photo.')
      }
      await preview.play()
      if (id === request.current) setReady(true)
    } catch (err) {
      if (id !== request.current) return
      closeCamera()
      setError(err.name === 'NotAllowedError'
        ? 'Camera permission denied. Allow camera access in your browser and try again.'
        : 'Could not open the camera. Check that it is connected and available, or upload a photo.')
    }
  }

  function takePhoto() {
    const preview = video.current
    const canvas = document.createElement('canvas')
    const scale = Math.min(1, 1920 / Math.max(preview.videoWidth, preview.videoHeight))
    canvas.width = Math.round(preview.videoWidth * scale)
    canvas.height = Math.round(preview.videoHeight * scale)
    if (!canvas.width || !canvas.height) return
    canvas.getContext('2d').drawImage(preview, 0, 0, canvas.width, canvas.height)
    closeCamera()
    update({uploading:true})
    canvas.toBlob(blob => {
      if (!blob) {
        update({uploading:false})
        setError('Could not capture the image. Please try again.')
        return
      }
      upload(new File([blob], 'expiry.jpg', {type:'image/jpeg'}))
    }, 'image/jpeg', 0.9)
  }

  function applyDates(review) {
    const detected = {}
    const patch = {detected, review, confirmed:false}
    for (const field of ['manufactured', 'expiry']) {
      const reading = review?.readings[field]
      if (reading?.date && !reading.warning && !(review.confidence < 60)) {
        detected[field] = reading.date
      }
      if (!line[field] || line[field] === line.detected[field]) {
        patch[field] = detected[field] || ''
      }
    }
    update(patch)
  }

  function removePhoto() {
    job.current?.abort()
    setReading(false)
    setCrop(null)
    setError('')
    applyDates(null)
    update({photo:null, file:null, uploading:false})
  }

  function point(event) {
    const rect = image.current.getBoundingClientRect()
    return {
      x: Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width)),
      y: Math.min(1, Math.max(0, (event.clientY - rect.top) / rect.height)),
    }
  }

  function selectArea(event) {
    if (!origin.current) return
    const {x,y} = point(event)
    const start = origin.current
    const width = Math.abs(x - start.x)
    const height = Math.abs(y - start.y)
    setCrop(width < 0.03 || height < 0.03 ? null : {
      x: Math.min(x,start.x), y: Math.min(y,start.y), width, height,
    })
  }

  async function scan(file, area, signal) {
    setReading(true)
    try {
      const {readDates} = await import('../services/readDates')
      if (signal.aborted) return
      const review = await readDates(file, area, signal)
      if (!signal.aborted) applyDates(review)
    } catch {
      if (!signal.aborted) applyDates(null)
    } finally {
      if (!signal.aborted) setReading(false)
    }
  }

  async function retryScan() {
    const {signal} = job.current = new AbortController()
    update({uploading:true})
    await scan(line.file, crop, signal)
    if (!signal.aborted) update({uploading:false})
  }

  async function upload(file) {
    setError('')
    if (!['image/jpeg','image/png','image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024) {
      setError('Choose a JPEG, PNG or WebP image up to 5 MB.')
      update({uploading:false})
      return
    }
    const {signal} = job.current = new AbortController()
    setCrop(null)
    update({uploading:true, file, photo:null, confirmed:false})
    const recognition = scan(file, null, signal)
    try {
      const body = new FormData()
      body.append('file', file)
      const {data} = await api.post('/api/uploads/batch-photo', body, {signal})
      if (!signal.aborted) update({photo:data.photo_url})
    } catch (err) {
      if (signal.aborted) return
      const detail = err.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Upload failed. Retry or remove the photo.')
    } finally {
      await recognition
      if (!signal.aborted) update({uploading:false})
    }
  }
  return <fieldset className="space-y-2 border-t border-slate-200 pt-3">
    <legend className="font-semibold">Expiry date photo (optional)</legend>
    <p className="text-sm text-slate-600">JPEG, PNG or WebP · Up to 5 MB</p>
    <div className="flex flex-wrap gap-3">
      <button type="button" className="rounded-lg bg-blue-50 p-2 text-blue-800" disabled={line.uploading} onClick={openCamera}>
        Capture photo
      </button>
      <dialog ref={dialog} aria-label="Expiry date camera" onCancel={e => { e.preventDefault(); closeCamera() }}
        className="m-auto w-[min(94vw,640px)] rounded-xl p-4 backdrop:bg-black/70">
        <h2 className="font-bold mb-3">Capture product dates</h2>
        <p className="text-sm mb-2">Fill the frame with the dates and their labels. Hold steady until the print is sharp.</p>
        {!ready && <p role="status">Waiting for camera access…</p>}
        <video ref={video} muted playsInline className="w-full max-h-[60dvh] rounded-lg bg-black"/>
        <div className="flex justify-between mt-4">
          <button type="button" onClick={closeCamera}>Cancel</button>
          <button type="button" disabled={!ready} className="rounded-lg bg-blue-700 px-4 py-2 text-white disabled:opacity-50" onClick={takePhoto}>
            Take photo
          </button>
        </div>
      </dialog>
      <label className="cursor-pointer rounded-lg bg-blue-50 p-2 text-blue-800 focus-within:ring">{line.photo ? 'Replace photo' : 'Upload photo'}
        <input className="sr-only" disabled={line.uploading} type="file" accept="image/jpeg,image/png,image/webp" onChange={e => {
          const file = e.target.files?.[0]
          e.target.value = ''
          if (file) upload(file)
        }}/>
      </label>
    </div>
    {line.file && <div className="flex items-center flex-wrap gap-3">
      <button type="button" className="rounded-lg border border-red-300 px-3 py-2 font-semibold text-red-700 bg-red-50" onClick={removePhoto}>
        Remove photo
      </button>
      {line.uploading && <p role="status">{reading ? 'Reading dates...' : 'Uploading...'}</p>}
    </div>}
    {line.batch && <p>Existing batches keep their recorded dates.</p>}
    {error && <p role="alert" className="text-red-800">{error}</p>}
    {line.file && <div className="rounded-lg bg-slate-50 p-3 space-y-3">
      <div className="relative w-fit max-w-full mx-auto">
        <img ref={image} className="block max-h-80 max-w-full rounded touch-none select-none cursor-crosshair"
          alt="Expiry date preview" draggable={false}
          onPointerDown={e => {
            e.currentTarget.setPointerCapture(e.pointerId)
            origin.current = point(e)
            setCrop(null)
          }}
          onPointerMove={selectArea}
          onPointerUp={e => { selectArea(e); origin.current = null }}
          onPointerCancel={() => { origin.current = null }}/>
        {crop && <div className="absolute pointer-events-none border-2 border-blue-600 bg-blue-500/10"
          style={{left:crop.x*100+'%',top:crop.y*100+'%',width:crop.width*100+'%',height:crop.height*100+'%'}}/>}
      </div>
      {!line.uploading && <>
        <p className="text-sm">Drag a box around both dates and their labels to read only that area.</p>
        <div className="flex gap-3 flex-wrap text-blue-800">
          <button type="button" onClick={retryScan}>{crop ? 'Read selected area' : 'Read dates again'}</button>
          {crop && <button type="button" onClick={() => setCrop(null)}>Clear selection</button>}
          {!line.photo && <button type="button" onClick={() => upload(line.file)}>Retry upload</button>}
        </div>
        {line.review ? <div role="status" className="space-y-2">
          {Number.isFinite(line.review.confidence) &&
            <p>Overall text confidence: {Math.round(line.review.confidence)}%</p>}
          {line.review.confidence < 60 && <p className="text-amber-900">Low confidence. Enter the dates manually.</p>}
          {['manufactured','expiry'].map(field => {
            const reading = line.review.readings[field]
            return <div key={field}>
              <strong>{field === 'expiry' ? 'Expiry' : 'Manufacturing'}</strong>
              {reading.label && ' (' + reading.label + ')'} {reading.date || reading.month}
              {reading.warning && <p className="text-amber-900">{reading.warning}</p>}
            </div>
          })}
        </div> : <p role="status">Automatic reading failed. Try a smaller area or enter the dates manually.</p>}
        {!line.batch && <label className="flex gap-2 items-start">
          <input type="checkbox" className="mt-1" required checked={line.confirmed}
            disabled={!line.expiry || line.manufactured > line.expiry}
            onChange={e => update({confirmed:e.target.checked})}/>
          I checked the dates above against the photo and corrected them if necessary.
        </label>}
      </>}
    </div>}
  </fieldset>
}
