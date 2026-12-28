import { useState } from 'react'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import { useAuth } from '../context/useAuth'
import api from '../services/api'
import Register, { Modal } from './Register'

const locations = [
  ['name', 'Name', 100], ['location_type', 'Location type', 100],
  ['zone', 'Zone', 100], ['aisle', 'Aisle', 100], ['rack', 'Rack', 100],
  ['shelf', 'Shelf', 100], ['pick_sequence', 'Pick sequence', undefined, 'number'],
  ['description', 'Description'],
]
const suppliers = [
  ['name', 'Name', 150], ['contact_person', 'Contact person', 120],
  ['phone', 'Phone', 30, 'tel'], ['email', 'Email', 120, 'email'], ['address', 'Address'],
]

export default function Directory({ resource }) {
  const { user } = useAuth()
  const rooms = resource === 'locations'
  const writable = rooms ? user.role_name?.toLowerCase() === 'admin' : user.can_edit_master_data
  const fields = rooms ? locations : suppliers
  const noun = rooms ? 'location' : 'supplier or donor'
  const [record, setRecord] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  function open(row) {
    setError('')
    setRecord(row)
  }
  async function write(method, id, data, refresh) {
    setBusy(true)
    setError('')
    try {
      await api({ method, url: '/api/' + resource + (id ? '/' + id : ''), data })
      setRecord(null)
      refresh()
    } catch (err) {
      const detail = err.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Could not complete this change. Check the details and try again.')
    } finally {
      setBusy(false)
    }
  }

  return <Register resource={resource} title={rooms ? 'Locations' : 'Suppliers & Donors'}
    subtitle={rooms ? 'Store rooms and storage positions in picking order.' : 'Contact details for purchasing and donations.'}
    action={writable && <button className="items-primary-btn" onClick={() => open({})}><Plus size={18}/> Add {noun}</button>}>
    {(rows, matches, refresh) => {
      const visible = rows.filter(row => fields.some(([key]) => matches(row[key])))
      if (rooms) visible.sort((a,b) => (a.pick_sequence ?? Infinity) - (b.pick_sequence ?? Infinity) || a.name.localeCompare(b.name))
      function save(event) {
        event.preventDefault()
        const data = Object.fromEntries([...new FormData(event.currentTarget)].map(([key, value]) => [key, value.trim() || null]))
        if (!data.name) return setError('Enter a name.')
        if (rooms && data.pick_sequence !== null) data.pick_sequence = Number(data.pick_sequence)
        write(record.id ? 'patch' : 'post', record.id, data, refresh)
      }
      return <>
        {!record && error && <p role="alert">{error}</p>}
        <div className="items-table-wrap"><table className="items-table">
          <thead><tr>{fields.map(([key,label]) => <th key={key}>{label}</th>)}{writable && <th>Actions</th>}</tr></thead>
          <tbody>{visible.map(row => <tr key={row.id}>
            {fields.map(([key]) => <td key={key}>{row[key] ?? '—'}</td>)}
            {writable && <td><div className="items-actions">
              <button disabled={busy} className="items-action-btn edit" aria-label={'Edit ' + row.name} onClick={() => open(row)}><Pencil size={16}/></button>
              <button disabled={busy} className="items-action-btn delete" aria-label={'Delete ' + row.name} onClick={() => {
                if (window.confirm('Delete ' + row.name + '?')) write('delete', row.id, null, refresh)
              }}><Trash2 size={16}/></button>
            </div></td>}
          </tr>)}</tbody>
        </table></div>
        {!visible.length && <p>No {resource} found.</p>}
        {record && <Modal title={(record.id ? 'Edit ' : 'Add ') + noun} close={() => !busy && open(null)}>
          <form onSubmit={save}>
            {fields.map(([key,label,length,type]) => <label key={key}>{label}{key === 'name' && ' *'}
              <input name={key} type={type || 'text'} min={type === 'number' ? 0 : undefined}
                max={type === 'number' ? 2147483647 : undefined} maxLength={length}
                placeholder={rooms && key === 'name' ? 'Main Shop or Backroom Store' : ''}
                required={key === 'name'} defaultValue={record[key] ?? ''}/>
            </label>)}
            {error && <p role="alert">{error}</p>}
            <button disabled={busy} className="items-primary-btn">{busy ? 'Saving…' : 'Save changes'}</button>
          </form>
        </Modal>}
      </>
    }}
  </Register>
}
