import { useState } from 'react'
import { Camera } from 'lucide-react'
import api from '../services/api'
import Register, { Modal } from './Register'

const statuses = ['ALL', 'AVAILABLE', 'QUARANTINED', 'IN_TRANSIT', 'EXPIRED', 'DEPLETED']

function Expiry({ date }) {
  const now = new Date()
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  const days = (Date.parse(date) - today) / 86400000
  if (days > 30) return null
  return <span className={'lot ' + (days <= 14 ? 'EXPIRED' : 'QUARANTINED')}>
    {days < 0 ? 'Past expiry' : days === 0 ? 'Expires today' : days <= 14 ? '≤ 14 days' : '≤ 30 days'}
  </span>
}

function Photo({ batch }) {
  const [open, setOpen] = useState(false)
  const [failed, setFailed] = useState(false)
  if (!batch.date_photo_url?.trim()) return <small>No photo</small>
  let src
  try {
    const url = new URL(batch.date_photo_url, new URL(api.defaults.baseURL || '/', window.location.href))
    if (['http:', 'https:'].includes(url.protocol)) src = url.href
  } catch {
    src = null
  }
  if (!src) return <small>Photo unavailable</small>
  return <>
    <button className="date-photo" onClick={() => { setFailed(false); setOpen(true) }}>
      <Camera size={17}/> View Date Photo
    </button>
    {open && <Modal title={'Expiry photo · ' + batch.batch_number} close={() => setOpen(false)}>
      <p>{batch.item_name} · Recorded expiry {batch.expiry_date}</p>
      {failed ? <p role="alert">Photo unavailable. Close and reopen to retry.</p> :
        <div className="photo-frame"><img src={src} alt={'Expiry date for ' + batch.batch_number} onError={() => setFailed(true)}/></div>}
    </Modal>}
  </>
}

export default function Batches() {
  const [status, setStatus] = useState('ALL')
  return <Register resource="batches" title="Batches & Expiry" subtitle="First expiry, first out (FEFO) · Earliest expiry first">
    {(rows, matches) => {
      const results = rows.filter(row => [row.item_name, row.sku, row.batch_number, row.location_name].some(matches))
      const visible = results.filter(row => status === 'ALL' || status === row.status)
      return <>
        <div className="lot-tabs" role="group" aria-label="Batch status">
          {statuses.map(key => <button key={key} aria-pressed={status === key} onClick={() => setStatus(key)}>
            {key.replace('_', ' ')} <b>{key === 'ALL' ? results.length : results.filter(row => row.status === key).length}</b>
          </button>)}
        </div>
        <div className="items-table-wrap"><table className="items-table">
          <thead><tr><th>Item / SKU</th><th>Batch</th><th>Status</th><th>Expiry ↑</th><th>Remaining</th><th>Location</th><th>Date photo</th></tr></thead>
          <tbody>{visible.map(row => <tr key={row.id}>
            <td><strong>{row.item_name}</strong><small>{row.sku}</small></td>
            <td>{row.batch_number}</td>
            <td><span className={'lot ' + row.status}>{row.status.replace('_',' ')}</span></td>
            <td>{row.expiry_date} <Expiry date={row.expiry_date}/></td>
            <td>{row.quantity_remaining} {row.base_uom}</td>
            <td>{row.location_name}</td>
            <td><Photo batch={row}/></td>
          </tr>)}</tbody>
        </table></div>
        {!visible.length && <p>No matching batches.</p>}
      </>
    }}
  </Register>
}
