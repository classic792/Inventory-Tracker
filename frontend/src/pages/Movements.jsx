import BarcodeScanner from '../components/BarcodeScanner'
import { useEffect, useState } from 'react'
import ExpiryPhoto from '../components/ExpiryPhoto'
import api from '../services/api'

const kinds = ['RECEIVING', 'SALE', 'RETURN_RESELLABLE', 'RETURN_QUARANTINE', 'TRANSFER_OUT', 'TRANSFER_IN']
const max = 2147483647
let nextLineId = 1
const blank = () => ({ id: nextLineId++, item: '', batch: '', number: '', manufactured: '', expiry: '', detected: {}, review:null, confirmed:false, file:null, qty: '', unit: '', expected: '' })
const field = 'block w-full min-w-0 rounded-lg border border-slate-300 bg-white px-3 py-2 mt-1 text-slate-900'
const action = 'rounded-lg bg-blue-800 text-white px-4 py-2 disabled:opacity-50'
const message = err => {
  const detail = err.response?.data?.detail
  return typeof detail === 'string' ? detail : detail?.[0]?.msg || 'Request failed. Check the connection and refresh.'
}

function datesReady(line) {
  const today = new Date().toLocaleDateString('sv-SE')
  const manufacturing = line.review?.readings.manufactured
  return line.photo && line.expiry >= today && line.manufactured <= today &&
    (!manufacturing?.label || !!line.manufactured)
}

function Line({ line, update, remove, index, catalog, kind, source, destination, supplier }) {
  const [code, setCode] = useState('')
  const [notice, setNotice] = useState('')
  const looking = !!line.looking
  const [choices, setChoices] = useState([])
  const item = catalog.items.find(x => x.id === Number(line.item))
  const receipt = kind === 'RECEIVING'
  const outbound = kind === 'SALE' || kind.startsWith('TRANSFER')
  const today = new Date().toLocaleDateString('sv-SE')
  const lots = catalog.batches.filter(b => {
    if (b.item_id !== item?.id) return false
    if (kind !== 'RETURN_QUARANTINE' && b.expiry_date < today) return false
    if (kind === 'TRANSFER_IN' && b.transfer_destination_id !== Number(destination)) return false
    if (outbound) return b.location_id === Number(source) && b.quantity_remaining > 0 &&
      b.status === (kind === 'TRANSFER_IN' ? 'IN_TRANSIT' : 'AVAILABLE')
    if (receipt) return b.location_id === Number(destination) && ['AVAILABLE','DEPLETED'].includes(b.status) &&
      (!supplier || b.supplier_id === Number(supplier))
    return b.status !== 'IN_TRANSIT'
  })
  const lot = lots.find(b => b.id === Number(line.batch))
  const factor = item?.pack_uom && line.unit === item.pack_uom ? item.pack_conversion_factor : 1
  const limit = Math.floor((outbound && lot ? lot.quantity_remaining : max) / factor)
  function select(x, scan) {
    update({ item: x.id, unit: scan && scan === x.outer_pack_barcode && x.pack_uom ? x.pack_uom : x.base_uom,
      batch: '', number: '', manufactured: '', expiry: '', detected: {}, review:null, confirmed:false, file:null, qty: '', expected: '', photo:null })
    setChoices([])
    setNotice('')
    setCode('')
  }
  async function lookup(value = code) {
    const scanned = value.trim()
    if (!scanned || looking) return
    setCode(scanned)
    setChoices([])
    update({looking:true})
    setNotice('')
    try {
      const { data } = await api.get('/api/items/lookup', { params: { code: scanned } })
      const matches = data.filter(x => x.is_active)
      if (matches.length === 1) select(matches[0], scanned)
      else {
        setChoices(matches)
        setNotice(matches.length ? 'Multiple matches. Select an item.' : 'No active match. Check the code or select an item.')
      }
    } catch (err) { setNotice(message(err)) }
    finally { update({looking:false}) }
  }

  return <section className="rounded-xl bg-white p-5 shadow-sm border border-slate-200 space-y-4">
    <div className="flex justify-between"><h2 className="font-bold">Line {index + 1}</h2>
      {remove && <button type="button" onClick={remove}>Remove line</button>}</div>
    <fieldset disabled={line.uploading} className="grid min-w-0 gap-4 md:grid-cols-2">
      {receipt && <div className="md:col-span-2 space-y-3">
        <h3 className="font-semibold">1. Identify the product</h3>
        <BarcodeScanner disabled={looking} onScan={lookup}/>
        {item && <p role="status" className="rounded-lg bg-blue-50 p-3 text-blue-900">{item.name} ({item.sku})</p>}
      </div>}
      <div><label htmlFor={line.id}>{receipt ? 'Handheld scanner or manual code' : 'Barcode or SKU'}</label>
        <div className="flex gap-2"><input className={field} id={line.id} value={code} disabled={looking}
          onChange={e => { setCode(e.target.value); setChoices([]); setNotice('') }}
          onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); lookup() } }}
          pattern="^$" title="Look up or clear this code before submitting"/>
          <button className={action} type="button" onClick={() => lookup()} disabled={looking || !code.trim()}>{looking ? 'Finding…' : 'Lookup'}</button>
        </div>{notice && <p role="status">{notice}</p>}</div>
      <label>{receipt ? 'Choose product manually' : 'Item'}<select className={field} required disabled={looking} value={choices.length ? '' : line.item}
        onChange={e => select(catalog.items.find(x => x.id === Number(e.target.value)), code.trim())}>
        <option value="" disabled>Select item</option>
        {(choices.length ? choices : catalog.items).map(x => <option key={x.id} value={x.id}>{x.sku} · {x.name}</option>)}
      </select></label>
    </fieldset>
    {receipt && item && !lot && <div hidden={looking || !!code}>
      <ExpiryPhoto key={line.item} line={line} update={update}/>
    </div>}
    <fieldset disabled={line.uploading || looking || (receipt && !!code)} className="grid min-w-0 gap-4 md:grid-cols-2">
      {item && <>
        {(!receipt || lots.length > 0) && <label>Batch<select className={field} required={outbound} disabled={receipt && !!line.file} value={line.batch} onChange={e => update({batch:e.target.value, confirmed:false})}>
          <option value="">{outbound ? 'Select source batch' : 'New batch'}</option>
          {lots.map(b => <option key={b.id} value={b.id}>#{b.id} · {b.batch_number} · {b.location_name} · {b.expiry_date} · {b.quantity_remaining} {item.base_uom}</option>)}
        </select></label>}
        {(!receipt || lot || line.file) && <>
        {receipt && <h3 className="font-semibold md:col-span-2">3. Enter quantity and review</h3>}
        {!outbound && !lot && <>
          <label>Batch number<input className={field} required pattern=".*\S.*" maxLength={100} value={line.number} onChange={e => update({number:e.target.value, confirmed:false})}/></label>
          {!receipt && <label>Expiry date<input className={field} type="date" required min={kind === 'RETURN_QUARANTINE' ? undefined : today} value={line.expiry} onChange={e => update({expiry:e.target.value, confirmed:false})}/></label>}
        </>}
        <label>Quantity<input className={field} required type="number" min="1" max={limit} value={line.qty} onChange={e => update({qty:e.target.value})}/></label>
        <label>Unit<select className={field} value={line.unit} onChange={e => update({unit:e.target.value})}>
          <option>{item.base_uom}</option>{item.pack_uom && <option>{item.pack_uom}</option>}
        </select></label>
        {receipt && <label>Expected quantity ({item.base_uom})<input className={field} type="number" min="0" max={max} value={line.expected} onChange={e => update({expected:e.target.value})}/></label>}
        <output className="self-end rounded-lg bg-blue-50 text-blue-900 p-3">{line.qty || 0} × {factor} = {line.qty * factor} {item.base_uom}</output>
        {receipt && line.photo && !line.uploading && !line.batch && <label className="md:col-span-2 flex gap-2 items-start">
          <input type="checkbox" className="mt-1" required checked={line.confirmed}
            disabled={!line.number.trim() || !datesReady(line)}
            onChange={e => update({confirmed:e.target.checked})}/>
          I confirm the batch number and scanned dates match the photo.
        </label>}
        </>}
      </>}
    </fieldset>
    {!line.batch && line.manufactured && line.expiry && line.manufactured > line.expiry &&
      <p role="alert" className="text-red-800">Manufacturing date must be on or before expiry.</p>}

  </section>
}

function MovementForm({ kind, saving, setSaving, draft }) {
  const [catalog, setCatalog] = useState(null)
  const [source, setSource] = useState('')
  const [destination, setDestination] = useState('')
  const [supplier, setSupplier] = useState('')
  const [lines, setLines] = useState(() => [{...blank(), ...draft}])
  const [error, setError] = useState('')
  const [result, setResult] = useState('')
  const [revision, setRevision] = useState(0)
  const transfer = kind.startsWith('TRANSFER')
  const receipt = kind === 'RECEIVING'
  useEffect(() => {
    const controller = new AbortController()
    Promise.all(['items','locations','batches','suppliers'].map(path =>
      api.get('/api/' + path, { signal:controller.signal })))
      .then(([items, locations, batches, suppliers]) => setCatalog({
        items:items.data.filter(x => x.is_active), locations:locations.data, batches:batches.data, suppliers:suppliers.data
      })).catch(err => { if (!controller.signal.aborted) setError(message(err)) })
    return () => controller.abort()
  }, [revision])
  function changeRoute(set, value) {
    set(value)
    setLines(old => old.map(line => ({ ...line, batch:'' })))
  }
  async function submit(e) {
    e.preventDefault()
    if (saving || lines.some(x => x.uploading || x.looking)) return
    setError('')
    setResult('')
    if (receipt && lines.some(x => !x.batch && (!x.number.trim() || !datesReady(x) || !x.qty))) {
      return setError('Scan a clear label with a valid expiry date, check the batch number and enter the quantity.')
    }
    if (receipt && lines.some(x => x.file && !x.photo)) {
      return setError('Retry the failed upload or remove the photo before posting.')
    }
    if (receipt && lines.some(x => !x.batch && x.photo && !x.confirmed)) {
      return setError('Review and confirm each photographed batch before posting.')
    }
    if (transfer && source === destination) return setError('Choose two different locations.')
    setSaving(true)
    try {
      const { data } = await api.post('/api/transactions', {
        transaction_type:kind, source_location_id:Number(source) || null,
        destination_location_id:Number(destination) || null, supplier_id:Number(supplier) || null,
        items:lines.map(line => ({
          item_id:line.item, scanned_quantity:Number(line.qty), scanned_uom:line.unit,
          ...(line.batch ? { batch_id:Number(line.batch) } : { batch_number:line.number.trim(), expiry_date:line.expiry,
            ...(receipt && line.manufactured && { manufacturing_date:line.manufactured }) }),
          ...(receipt && line.photo && { date_photo_url:line.photo }),
          ...(receipt && line.expected !== '' && { expected_quantity:Number(line.expected) }),
        }))
      })
      setResult(data.reference_number + ' · ' + data.status.replaceAll('_',' '))
      setLines([blank()])
      setCatalog(null)
      setRevision(n => n + 1)
    } catch (err) { setError(message(err)) }
    finally { setSaving(false) }
  }
  function picker(label, value, set, options, required = true) {
    return <label>{label}<select className={field} required={required} value={value} onChange={e => changeRoute(set,e.target.value)}>
      <option value="">{required ? 'Choose location' : 'None'}</option>
      {options.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}
    </select></label>
  }
  return <>
    {result && <p className="break-all text-blue-800" role="status">{result}</p>}
    {error && <p className="text-red-800" role="alert">{error}</p>}
    {!catalog ? error ? <button onClick={() => { setError(''); setRevision(n => n+1) }}>Retry</button> : <p>Loading inventory…</p> :
      <form onSubmit={submit}>
        <fieldset className="space-y-5 min-w-0" disabled={saving}>
          <div className="grid gap-4 md:grid-cols-2">
            {(transfer || kind === 'SALE') && picker('Source',source,setSource,catalog.locations)}
            {kind !== 'SALE' && picker('Destination',destination,setDestination,catalog.locations)}
            {receipt && picker('Supplier or donor',supplier,setSupplier,catalog.suppliers,false)}
          </div>
          {kind === 'TRANSFER_IN' && <p>Choose the original dispatch route. For dispatches made on the Transfers page, confirm receipt there.</p>}
          {lines.map((line,index) => <Line key={line.id} {...{line,index,catalog,kind,source,destination,supplier}}
            update={patch => setLines(old => old.map(x => x.id === line.id ? {...x,...patch} : x))}
            remove={lines.length > 1 && (() => setLines(old => old.filter(x => x.id !== line.id)))}/>)}
          <div className="flex justify-between gap-3">
            <button type="button" onClick={() => setLines(old => [...old,blank()])}>+ Add line</button>
            <button className={action} disabled={saving || lines.some(x => x.uploading || x.looking)}>{saving ? 'Posting…' : 'Post movement'}</button>
          </div>
        </fieldset>
      </form>}
  </>
}

export default function Movements({ draft, setDraft }) {
  useEffect(() => {
    if (draft) setDraft(null)
  }, [draft, setDraft])
  const [saving, setSaving] = useState(false)
  const [kind,setKind] = useState(kinds[0])
  return <div className="max-w-5xl mx-auto space-y-5 p-4 md:p-8">
    <h1 className="text-3xl font-bold">Stock movements</h1>
    <label className="block">Movement type<select disabled={saving} className={field} value={kind} onChange={e => setKind(e.target.value)}>
      {kinds.map(k => <option value={k} key={k}>{k.replaceAll('_',' ')}</option>)}
    </select></label>
    <MovementForm draft={draft} key={kind} kind={kind} saving={saving} setSaving={setSaving}/>
  </div>
}
