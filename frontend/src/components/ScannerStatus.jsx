import { useEffect, useState } from 'react'
import { disconnectScanner, hasScanner, scannerRequest } from '../services/scanner'

export default function ScannerStatus() {
  const [status,setStatus] = useState(null)
  useEffect(() => {
    let timer, generation = 0
    function reset() {
      generation++
      clearTimeout(timer)
      setStatus(null)
    }
    async function refresh() {
      clearTimeout(timer)
      const current = ++generation
      try {
        const result = await scannerRequest('status')
        const data = result.ok && await result.json()
        if (current !== generation) return
        if (!data?.approved) return reset()
        setStatus(data)
      } catch {
        if (current !== generation) return
        setStatus({online:false})
      }
      timer = setTimeout(refresh,4000)
    }
    if (hasScanner()) refresh()
    window.addEventListener('scanner:on',refresh)
    window.addEventListener('scanner:off',reset)
    return () => {
      generation++
      clearTimeout(timer)
      window.removeEventListener('scanner:on',refresh)
      window.removeEventListener('scanner:off',reset)
    }
  },[])
  if (!status) return null
  return <aside className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-50 px-4 py-2 text-sm">
    <span role="status" className={status.online ? 'text-green-800' : 'text-amber-800'}>
      {status.online ? 'Mobile scanner connected' : 'Waiting for phone'} · {status.device || 'Scanner'}
    </span>
    <button type="button" className="font-semibold text-red-800" onClick={disconnectScanner}>Disconnect</button>
  </aside>
}
