
import { useEffect, useState } from 'react'
import ReportChart from '../components/ReportChart'
import api from '../services/api'
import './Reports.css'

function Reports() {
  const [dashboard, setDashboard] = useState(null)
  const [movements, setMovements] = useState([])
  const [adjustments, setAdjustments] = useState([])
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [activeTab, setActiveTab] = useState('movements')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [filters, setFilters] = useState({})
  const [exporting, setExporting] = useState(false)

  function loadReports(clear = false) {
    if (!clear && startDate && endDate && startDate > endDate) {
      setError('Start date must be on or before the end date.')
      return
    }
    setError('')
    setLoading(true)
    setFilters(clear ? {} : { start_date:startDate || undefined, end_date:endDate || undefined })
  }

  useEffect(() => {
    const controller = new AbortController()
    const config = {signal:controller.signal}
    Promise.all([
      api.get('/api/reports/dashboard', config),
      api.get('/api/reports/movements', {...config, params:filters}),
      api.get('/api/reports/adjustments', {...config, params:filters}),
    ]).then(([overview, activity, corrections]) => {
      setDashboard(overview.data)
      setMovements(activity.data)
      setAdjustments(corrections.data)
    }).catch(() => {
      if (!controller.signal.aborted) {
        setDashboard(null)
        setError('Reports unavailable. Check your connection and retry.')
      }
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [filters])

  async function download(type, format) {
    setExporting(true)
    setError('')
    try {
      const {data} = await api.get('/api/reports/export', {
        params: { report_type:type, format, ...(type === 'inventory' ? {} : filters) },
        responseType:'blob',
      })
      const link = document.createElement('a')
      link.href = URL.createObjectURL(data)
      link.download = 'stockflow_' + type + '.' + format
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 1000)
    } catch {
      setError('Export failed. Please try again.')
    } finally {
      setExporting(false)
    }
  }

  function exportsFor(type) {
    return <div className="flex flex-wrap gap-2">
      <button disabled={exporting} onClick={() => download(type,'csv')}>Export CSV</button>
      <button disabled={exporting} onClick={() => download(type,'xlsx')}>Export Excel</button>
    </div>
  }

  const formatDate = (value) => {
    if (!value) return '—'
    if (value.length === 10) return value
    return new Date(value).toLocaleDateString()
  }

  if (loading) {
    return <div className="reports-page"><p>Loading reports...</p></div>
  }

  if (!dashboard) {
    return (
      <div className="reports-page">
        <p className="reports-error">{error || 'Reports unavailable'}</p>
        <button onClick={() => loadReports()}>Try again</button>
      </div>
    )
  }

  const summary = dashboard.summary

  return (
    <div className="reports-page">
      <div className="reports-header">
        <div>
          <span className="reports-eyebrow">STOCKFLOW ANALYTICS</span>
          <h1>Reports & Analytics</h1>
          <p>Monitor inventory performance and stock activities.</p>
        </div>
        <button className="reports-refresh" onClick={() => loadReports()}>
          ↻ Refresh Reports
        </button>
      </div>

      {error && <p className="reports-error">{error}</p>}

      <div className="reports-summary-grid">
        <div className="report-stat">
          <span>Total Active Products</span>
          <strong>{summary.total_active_items}</strong>
          <small>Registered products</small>
        </div>

        <div className="report-stat">
          <span>Total Stock Quantity</span>
          <strong>{summary.total_stock_quantity.toLocaleString()}</strong>
          <small>All positive stock balances</small>
        </div>

        <div className="report-stat">
          <span>Available Stock</span>
          <strong>{summary.available_stock_quantity.toLocaleString()}</strong>
          <small>Ready for use</small>
        </div>

        <div className="report-stat">
          <span>Stock Valuation</span>
          <strong>GH₵ {Number(summary.stock_valuation).toLocaleString()}</strong>
          <small>Available stock at unit cost</small>
        </div>
      </div>

      <div className="reports-section-heading">
        <div>
          <h2>Stock Health</h2>
          <p>Inventory alerts and expiry monitoring.</p>
        </div>
        {exportsFor('inventory')}
      </div>

      <div className="reports-data-grid">
        <ReportChart title="Current units by stock status" counts={dashboard.stock_by_status}/>
        <ReportChart title="Movement lines by type · filtered history" counts={movements.reduce((counts, row) => {
          counts[row.transaction_type] = (counts[row.transaction_type] || 0) + 1
          return counts
        }, {})}/>
      </div>
      <div className="reports-health-grid">
        <div className="health-card">
          <span className="health-icon">!</span>
          <div>
            <strong>{summary.low_stock_items}</strong>
            <p>Low Stock Items</p>
          </div>
        </div>

        <div className="health-card">
          <span className="health-icon expired-icon">×</span>
          <div>
            <strong>{summary.expired_batches}</strong>
            <p>Expired Batches</p>
          </div>
        </div>

        <div className="health-card">
          <span className="health-icon warning-icon">◷</span>
          <div>
            <strong>{summary.near_expiry_batches}</strong>
            <p>Near Expiry (30 days)</p>
          </div>
        </div>

        <div className="health-card">
          <span className="health-icon">▦</span>
          <div>
            <strong>{summary.total_batches}</strong>
            <p>Total Batches</p>
          </div>
        </div>
      </div>

      <div className="reports-data-grid">
        <section className="reports-panel">
          <div className="panel-heading">
            <div>
              <h3>Low Stock Items</h3>
              <p>Products at or below their reorder point.</p>
            </div>
          </div>

          {dashboard.low_stock.length === 0 ? (
            <p className="empty-report">All products are above their reorder points.</p>
          ) : (
            <div className="reports-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Available</th>
                    <th>Reorder Point</th>
                    <th>Shortage</th>
                  </tr>
                </thead>
                <tbody>
                  {dashboard.low_stock.map((item) => (
                    <tr key={item.item_id}>
                      <td>{item.item_name}<small>{item.sku}</small></td>
                      <td>{item.quantity_available} {item.base_uom}</td>
                      <td>{item.reorder_point}</td>
                      <td>{item.shortage}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="reports-panel">
          <div className="panel-heading">
            <div>
              <h3>Expired Stock</h3>
              <p>Batches past their expiry date.</p>
            </div>
          </div>

          {dashboard.expired_stock.length === 0 ? (
            <p className="empty-report">No expired stock found.</p>
          ) : (
            <div className="reports-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Quantity</th>
                    <th>Expiry Date</th>
                  </tr>
                </thead>
                <tbody>
                  {dashboard.expired_stock.map((batch) => (
                    <tr key={batch.batch_id}>
                      <td>{batch.item_name}<small>{batch.batch_number}</small></td>
                      <td>{batch.quantity} {batch.base_uom}</td>
                      <td>{formatDate(batch.expiry_date)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      <section className="reports-panel history-panel">
        <div className="reports-section-heading history-heading">
          <div>
            <h2>Activity History</h2>
            <p>Review stock movements and adjustments.</p>
          </div>
          {exportsFor(activeTab)}
        </div>

        <div className="reports-filters">
          <label>
            From
            <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </label>
          <label>
            To
            <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </label>
          <button onClick={() => loadReports()}>Apply Filters</button>
          <button className="clear-filter" onClick={() => {
            setStartDate('')
            setEndDate('')
            loadReports(true)
          }}>Clear</button>
        </div>

        <div className="reports-tabs">
          <button className={activeTab === 'movements' ? 'active' : ''} onClick={() => setActiveTab('movements')}>
            Stock Movements ({movements.length})
          </button>
          <button className={activeTab === 'adjustments' ? 'active' : ''} onClick={() => setActiveTab('adjustments')}>
            Adjustments ({adjustments.length})
          </button>
        </div>

        {activeTab === 'movements' ? (
          movements.length === 0 ? (
            <p className="empty-report">No stock movements found for this period.</p>
          ) : (
            <div className="reports-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Reference</th>
                    <th>Movement</th>
                    <th>Product</th>
                    <th>Quantity</th>
                    <th>Source</th>
                    <th>Destination</th>
                    <th>Performed By</th>
                    <th>Date</th>
                  </tr>
                </thead>
                <tbody>
                  {movements.map((record, index) => (
                    <tr key={`${record.transaction_id}-${index}`}>
                      <td>{record.reference_number}</td>
                      <td><span className="report-tag">{record.movement_type}</span></td>
                      <td>{record.item_name}<small>{record.sku}</small></td>
                      <td>{record.quantity} {record.unit}</td>
                      <td>{record.source_location || '—'}</td>
                      <td>{record.destination_location || '—'}</td>
                      <td>{record.performed_by || '—'}</td>
                      <td>{formatDate(record.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : (
          adjustments.length === 0 ? (
            <p className="empty-report">No stock adjustments found for this period.</p>
          ) : (
            <div className="reports-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Batch</th>
                    <th>Adjustment</th>
                    <th>Expected</th>
                    <th>Counted</th>
                    <th>Difference</th>
                    <th>Approved By</th>
                    <th>Date</th>
                  </tr>
                </thead>
                <tbody>
                  {adjustments.map((record) => (
                    <tr key={record.id}>
                      <td>{record.item_name}<small>{record.sku}</small></td>
                      <td>{record.batch_number}</td>
                      <td>{record.adjustment_type}</td>
                      <td>{record.expected_quantity}</td>
                      <td>{record.counted_quantity}</td>
                      <td>{record.quantity_delta > 0 ? '+' : ''}{record.quantity_delta}</td>
                      <td>{record.approved_by}</td>
                      <td>{formatDate(record.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}
      </section>
    </div>
  )
}

export default Reports
