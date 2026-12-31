import { useEffect, useRef, useState } from 'react'

export default function BarcodeCrop({ file, accept }) {
  const image = useRef(null)
  const origin = useRef(null)
  const [crop, setCrop] = useState(null)
  const [reading, setReading] = useState(true)
  const [codes, setCodes] = useState([])
  const [message, setMessage] = useState('')

  async function scan(area) {
    setReading(true)
    setCodes([])
    try {
      const { readBarcode } = await import('../services/readBarcode')
      const results = await readBarcode(image.current, area)
      setCodes(results)
      setMessage(results.length ? 'Check the digits against the package before accepting.' :
        'No clear match. Draw a tighter box or try a sharper photo.')
    } catch {
      setMessage('Could not process this photo. Try another image.')
    } finally { setReading(false) }
  }

  useEffect(() => {
    const url = URL.createObjectURL(file)
    image.current.src = url
    return () => URL.revokeObjectURL(url)
  }, [file])

  function point(e) {
    const box = image.current.getBoundingClientRect()
    return [Math.max(0, Math.min(1,(e.clientX-box.left)/box.width)),
      Math.max(0, Math.min(1,(e.clientY-box.top)/box.height))]
  }

  function move(e) {
    if (!origin.current) return
    const [x,y] = point(e)
    const [a,b] = origin.current
    const width = Math.abs(x-a), height = Math.abs(y-b)
    setCrop(width < 0.02 || height < 0.02 ? null :
      { x:Math.min(x,a), y:Math.min(y,b), width, height })
  }

  return <div className="space-y-3">
    <h2 className="font-bold">Crop barcode</h2>
    <p>Drag around one barcode. Include the blank space at both ends. Sideways labels work too.</p>
    <div className="relative mx-auto w-fit max-w-full overflow-hidden rounded-lg">
      <img ref={image} draggable={false} alt="Product barcode" onLoad={() => scan(null)}
        onError={() => {setReading(false); setMessage('Cannot open image. Try a JPEG or PNG.')}}
        className="block max-h-[48dvh] max-w-full touch-none select-none cursor-crosshair"
        onPointerDown={e => {
          if (reading || !e.isPrimary) return
          e.currentTarget.setPointerCapture(e.pointerId)
          origin.current = point(e)
          setCrop(null)
          setCodes([])
          setMessage('')
        }}
        onPointerMove={move}
        onPointerUp={e => {move(e); origin.current = null}}
        onPointerCancel={() => {origin.current = null}}/>
      {crop && <div className="absolute pointer-events-none border-2 border-cyan-300"
        style={{left:crop.x*100+'%',top:crop.y*100+'%',width:crop.width*100+'%',height:crop.height*100+'%',boxShadow:'0 0 0 100vw #0008'}}/>}
    </div>
    <div className="flex gap-4">
      <button type="button" disabled={reading} className="rounded-lg bg-blue-800 px-3 py-2 text-white" onClick={() => scan(crop)}>
        {crop ? 'Scan crop' : 'Scan full photo'}
      </button>
      {crop && <button type="button" disabled={reading} onClick={() => {setCrop(null); scan(null)}}>Reset crop</button>}
    </div>
    <p role="status">{reading ? 'Reading barcode…' : message}</p>
    {codes.map(code => <button type="button" key={code} onClick={() => accept(code)}
      className="block rounded-lg bg-green-800 text-white px-3 py-2 break-all">Use {code}</button>)}
  </div>
}
