import { useEffect, useState } from 'react'
import api from '../services/api'

export default function Notifications() {
  const [tasks, setTasks] = useState(null)
  const [stock, setStock] = useState(null)
  const [filter, setFilter] = useState('All')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [version, setVersion] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    const config = {signal:controller.signal}
    api.get('/api/notifications', config).then(r => setTasks(r.data))
      .catch(() => { if (!controller.signal.aborted) setError('Could not load tasks.') })
    api.get('/api/reports/dashboard', config).then(r => setStock(r.data))
      .catch(() => { if (!controller.signal.aborted) setError('Could not load stock alerts.') })
    return () => controller.abort()
  }, [version])
  async function change(id, action) {
    setBusy(true)
    setError('')
    try {
      const {data} = await api.patch('/api/notifications/' + id + '/' + action)
      setTasks(rows => rows.map(t => t.id === id ? data : t))
    } catch { setError('Unable to update task. Refresh and check your permissions.') }
    finally { setBusy(false) }
  }
  const visible = tasks?.filter(t => filter === 'All' || (filter === 'Unread' && !t.is_read) ||
    (filter === 'Open' && !t.is_resolved) || (filter === 'Resolved' && t.is_resolved))
  return <div className="p-4 md:p-8 max-w-6xl mx-auto space-y-5">
    <div className="flex justify-between gap-3 flex-wrap">
      <h1 className="font-bold text-3xl">Notifications</h1>
      <button disabled={busy} onClick={() => { setError(''); setStock(null); setTasks(null); setVersion(v => v+1) }}>Refresh</button>
    </div>
    {error && <p className="text-red-800" role="alert">{error}</p>}
    <div className="grid gap-5 lg:grid-cols-3">
      <section className="lg:col-span-2 space-y-3">
        <div className="flex flex-wrap gap-2">{['All','Unread','Open','Resolved'].map(f =>
          <button className="rounded-full px-4 py-2 bg-white aria-pressed:bg-blue-700 aria-pressed:text-white"
            key={f} aria-pressed={filter === f} onClick={() => setFilter(f)}>{f}</button>)}</div>
        {!tasks && !error && <p>Loading tasks…</p>}
        {visible?.length === 0 && <p>No matching tasks.</p>}
        {visible?.map(t => <article className="bg-white p-4 rounded-xl shadow-sm space-y-2" key={t.id}>
          <h2 className="font-bold">{t.alert_type.replaceAll('_',' ')} · {t.is_resolved ? 'Resolved' : 'Open'}</h2>
          <p>{t.message}</p>
          <p className="text-sm text-slate-600">{t.batch_id && 'Batch #' + t.batch_id + ' · '}
            {new Date(t.created_at).toLocaleString()} · {t.user_id ? 'Personal' : 'Shared'} · {t.is_read ? 'Read' : 'Unread'}</p>
          <div className="flex gap-5 text-blue-800">
            {!t.is_read && <button disabled={busy} onClick={() => change(t.id,'read')}>Mark read</button>}
            {t.can_resolve && !t.is_resolved && <button disabled={busy} onClick={() => change(t.id,'resolve')}>Resolve task</button>}
          </div>
        </article>)}
      </section>
      {stock && <aside className="space-y-3 rounded-xl bg-white p-4 self-start">
        <h2 className="font-bold">Live inventory alerts</h2>
        {['expired_stock','near_expiry_stock','low_stock'].map(key => <section key={key}>
          <h3 className="text-sm font-semibold uppercase text-amber-800">{key.replaceAll('_',' ')} ({stock[key].length})</h3>
          {stock[key].map(row => <p className="py-2 border-b border-slate-100" key={row.batch_id ?? row.item_id}>
            {row.item_name} · {row.expiry_date ? [row.batch_number,row.location,row.expiry_date].join(' · ') : row.quantity_available + ' ' + row.base_uom + ' available'}
          </p>)}
        </section>)}
      </aside>}
    </div>
  </div>
}
