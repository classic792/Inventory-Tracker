import { useEffect, useRef, useState } from 'react'
import { RefreshCw, Search, X } from 'lucide-react'
import api from '../services/api'
import './Items.css'
import './Register.css'

export function Modal({ title, close, children }) {
  const ref = useRef(null)
  useEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return <dialog ref={ref} className="register-dialog" aria-label={title} onCancel={close}>
    <header><h2>{title}</h2><button onClick={close} aria-label="Close"><X /></button></header>
    {children}
  </dialog>
}

export default function Register({ resource, title, subtitle, action, children }) {
  const [rows, setRows] = useState(null)
  const [failed, setFailed] = useState(false)
  const [version, setVersion] = useState(0)
  const [query, setQuery] = useState('')
  function refresh() {
    setRows(null)
    setFailed(false)
    setVersion(v => v + 1)
  }
  useEffect(() => {
    let active = true
    api.get('/api/' + resource)
      .then(({ data }) => { if (active) setRows(data) })
      .catch(() => { if (active) setFailed(true) })
    return () => { active = false }
  }, [resource, version])

  return <div className="items-page register">
    <div className="items-page-header">
      <div><span className="items-eyebrow">INVENTORY MANAGEMENT</span>
        <h1>{title}</h1><p>{subtitle}</p>
      </div>{action}
    </div>
    <section className="items-content-card">
      <div className="items-toolbar">
        <label className="items-search"><Search size={18}/>
          <input type="search" placeholder={'Search ' + resource + '…'} aria-label={'Search ' + resource}
            value={query} onChange={e => setQuery(e.target.value)} />
        </label>
        <button className="items-refresh-btn" onClick={refresh}><RefreshCw size={16}/> Refresh</button>
      </div>
      {failed ? <p role="alert">Unable to load {resource}. Try refreshing.</p>
        : rows === null ? <p role="status">Loading…</p>
        : children(rows, value => String(value ?? '').toLowerCase().includes(query.trim().toLowerCase()), refresh)}
    </section>
  </div>
}
