import { useEffect, useMemo, useState } from 'react'
import api from '../services/api'
import './Inventory.css'

function Inventory() {
  const [batches, setBatches] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [locationFilter, setLocationFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')

  const fetchRecords = () => api.get('/api/batches').then((response) => {
    setBatches(Array.isArray(response.data) ? response.data : [])
  }).catch(err => {
    setError(
      err.response?.data?.detail ||
      'Unable to load inventory. Please check your backend connection.'
    )
  }).finally(() => setLoading(false))

  const loadInventory = () => {
    setLoading(true)
    setError('')
    return fetchRecords()
  }

  useEffect(() => {
    fetchRecords()
  }, [])

  const getStockStatus = (batch) => {
    const remaining = Number(batch.quantity_remaining || 0)
    const received = Number(batch.quantity_received || 0)
    const expiry = batch.expiry_date
      ? new Date(`${batch.expiry_date}T00:00:00`)
      : null

    const today = new Date()
    today.setHours(0, 0, 0, 0)

    if (remaining <= 0) return 'Depleted'

    if (expiry && !Number.isNaN(expiry.getTime())) {
      if (expiry < today) return 'Expired'

      const daysLeft = Math.ceil(
        (expiry - today) / (1000 * 60 * 60 * 24)
      )

      if (daysLeft <= 30) return 'Expiring Soon'
    }

    if (received > 0 && remaining <= received * 0.2) {
      return 'Low Stock'
    }

    return 'Healthy'
  }

  const locations = useMemo(() => {
    return [...new Set(
      batches.map(batch => batch.location_name).filter(Boolean)
    )]
  }, [batches])

  const filteredBatches = useMemo(() => {
    return batches.filter(batch => {
      const term = search.toLowerCase()

      const matchesSearch =
        String(batch.item_name || '').toLowerCase().includes(term) ||
        String(batch.sku || '').toLowerCase().includes(term) ||
        String(batch.batch_number || '').toLowerCase().includes(term)

      const matchesLocation =
        locationFilter === 'all' ||
        batch.location_name === locationFilter

      const matchesStatus =
        statusFilter === 'all' ||
        getStockStatus(batch) === statusFilter

      return matchesSearch && matchesLocation && matchesStatus
    })
  }, [batches, search, locationFilter, statusFilter])

  const totalQuantity = batches.reduce(
    (total, batch) => total + Number(batch.quantity_remaining || 0),
    0
  )

  const lowStockCount = batches.filter(batch =>
    ['Low Stock', 'Expiring Soon'].includes(getStockStatus(batch))
  ).length

  const expiredCount = batches.filter(
    batch => getStockStatus(batch) === 'Expired'
  ).length

  const formatNumber = value =>
    new Intl.NumberFormat().format(value)

  const formatDate = value => {
    if (!value) return '—'

    const date = new Date(`${value}T00:00:00`)

    return Number.isNaN(date.getTime())
      ? value
      : date.toLocaleDateString()
  }

  return (
    <div className="inventory-page">

      <div className="inventory-header">
        <div>
          <p className="inventory-eyebrow">STOCK CONTROL</p>
          <h1>Inventory Management</h1>
          <p className="inventory-subtitle">
            Monitor stock levels, batches, locations and expiry dates.
          </p>
        </div>

        <button
          className="inventory-refresh"
          onClick={loadInventory}
          disabled={loading}
        >
          ↻ {loading ? 'Refreshing...' : 'Refresh Inventory'}
        </button>
      </div>

      <div className="inventory-summary">

        <div className="inventory-stat">
          <div className="inventory-stat-icon blue">▦</div>
          <div>
            <p>Total Batches</p>
            <h2>{formatNumber(batches.length)}</h2>
            <span>Recorded stock batches</span>
          </div>
        </div>

        <div className="inventory-stat">
          <div className="inventory-stat-icon purple">▤</div>
          <div>
            <p>Available Stock</p>
            <h2>{formatNumber(totalQuantity)}</h2>
            <span>Remaining units</span>
          </div>
        </div>

        <div className="inventory-stat">
          <div className="inventory-stat-icon orange">!</div>
          <div>
            <p>Stock Alerts</p>
            <h2>{formatNumber(lowStockCount)}</h2>
            <span>Low stock or expiring batches</span>
          </div>
        </div>

        <div className="inventory-stat">
          <div className="inventory-stat-icon red">⌛</div>
          <div>
            <p>Expired Batches</p>
            <h2>{formatNumber(expiredCount)}</h2>
            <span>Require attention</span>
          </div>
        </div>

      </div>

      <div className="inventory-content">

        <div className="inventory-table-header">
          <div>
            <h2>Stock Overview</h2>
            <p>View and monitor all recorded inventory batches.</p>
          </div>

          <span className="inventory-record-count">
            {filteredBatches.length} records
          </span>
        </div>

        <div className="inventory-filters">

          <div className="inventory-search">
            <span>⌕</span>
            <input
              type="text"
              placeholder="Search item, SKU or batch number..."
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
          </div>

          <select
            value={locationFilter}
            onChange={e => setLocationFilter(e.target.value)}
          >
            <option value="all">All Locations</option>
            {locations.map(location => (
              <option key={location} value={location}>
                {location}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={e => setStatusFilter(e.target.value)}
          >
            <option value="all">All Stock Status</option>
            <option value="Healthy">Healthy</option>
            <option value="Low Stock">Low Stock</option>
            <option value="Expiring Soon">Expiring Soon</option>
            <option value="Expired">Expired</option>
            <option value="Depleted">Depleted</option>
          </select>

        </div>

        {error && (
          <div className="inventory-error">
            {error}
            <button onClick={loadInventory}>Try Again</button>
          </div>
        )}

        <div className="inventory-table-wrapper">
          <table className="inventory-table">
            <thead>
              <tr>
                <th>ITEM DETAILS</th>
                <th>BATCH NUMBER</th>
                <th>LOCATION</th>
                <th>QUANTITY IN</th>
                <th>AVAILABLE</th>
                <th>EXPIRY DATE</th>
                <th>STOCK STATUS</th>
              </tr>
            </thead>

            <tbody>
              {loading ? (
                <tr>
                  <td colSpan="7" className="inventory-empty">
                    Loading inventory...
                  </td>
                </tr>
              ) : error ? (
                <tr>
                  <td colSpan="7" className="inventory-empty">
                    Inventory could not be loaded.
                  </td>
                </tr>
              ) : filteredBatches.length === 0 ? (
                <tr>
                  <td colSpan="7" className="inventory-empty">
                    No inventory records found.
                  </td>
                </tr>
              ) : (
                filteredBatches.map(batch => {
                  const status = getStockStatus(batch)

                  return (
                    <tr key={batch.id}>
                      <td>
                        <div className="inventory-item-name">
                          {batch.item_name}
                        </div>
                        <span className="inventory-sku">
                          {batch.sku}
                        </span>
                      </td>

                      <td>{batch.batch_number}</td>

                      <td>{batch.location_name}</td>

                      <td>
                        {formatNumber(batch.quantity_received)}
                        {' '}
                        {batch.base_uom}
                      </td>

                      <td>
                        <strong className="inventory-quantity">
                          {formatNumber(batch.quantity_remaining)}
                        </strong>
                        {' '}
                        {batch.base_uom}
                      </td>

                      <td>{formatDate(batch.expiry_date)}</td>

                      <td>
                        <span
                          className={`inventory-status ${status
                            .toLowerCase()
                            .replaceAll(' ', '-')}`}
                        >
                          {status}
                        </span>
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>

      </div>
    </div>
  )
}

export default Inventory