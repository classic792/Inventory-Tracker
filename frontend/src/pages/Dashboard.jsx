
import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import warehouseBg from '../assets/rear.jpg'

import {
  Package,
  Boxes,
  AlertTriangle,
  TrendingUp,
  ArrowDownToLine,
  ArrowUpFromLine,
  ArrowLeftRight,
  Clock,
  MoreHorizontal,
} from 'lucide-react'

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'

import api from '../services/api'

function formatNumber(value) {
  return Number(value || 0).toLocaleString()
}

function getMovementType(movement) {
  const type = String(
    movement.transaction_type || movement.movement_type || ''
  ).toUpperCase()

  if (['RECEIVING','TRANSFER_IN','RETURN_RESELLABLE','RETURN_QUARANTINE'].includes(type)) return 'in'
  if (['SALE','TRANSFER_OUT','STOCK ISSUE'].includes(type)) return 'out'

  return 'transfer'
}

function formatTime(dateValue) {
  if (!dateValue) return 'Date unavailable'

  const date = new Date(dateValue)

  if (Number.isNaN(date.getTime())) return 'Date unavailable'

  const difference = Math.max(0, Date.now() - date.getTime())
  const minutes = Math.floor(difference / 60000)

  if (minutes < 1) return 'Just now'
  if (minutes < 60) return `${minutes} minutes ago`

  const hours = Math.floor(minutes / 60)

  if (hours < 24) return `${hours} hours ago`

  const days = Math.floor(hours / 24)

  if (days < 7) return `${days} days ago`

  return date.toLocaleDateString()
}

function StatCard({ title, value, description, icon: Icon, color, background }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span>{title}</span>

        <div className="stat-icon" style={{ color, background }}>
          <Icon size={21} />
        </div>
      </div>

      <h2>{formatNumber(value)}</h2>

      <p className="stat-change">
        {description}
      </p>
    </div>
  )
}

function Dashboard() {
  const [report, setReport] = useState(null)
  const [movements, setMovements] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    async function loadDashboard() {
      try {
        setLoading(true)
        setError('')

        const [dashboardResponse, movementsResponse] = await Promise.all([
          api.get('/api/reports/dashboard'),
          api.get('/api/reports/movements'),
        ])

        if (!active) return

        setReport(dashboardResponse.data)
        setMovements(
          Array.isArray(movementsResponse.data)
            ? movementsResponse.data
            : []
        )
      } catch (err) {
        if (!active) return

        setError(
          err.response?.data?.detail ||
          'Unable to load dashboard information. Please refresh the page.'
        )
      } finally {
        if (active) setLoading(false)
      }
    }

    loadDashboard()

    return () => {
      active = false
    }
  }, [])

  const summary = report?.summary || {}

  const receivedQuantity = movements.reduce((total, movement) => {
    return getMovementType(movement) === 'in'
      ? total + Number(movement.quantity || 0)
      : total
  }, 0)

  const issuedQuantity = movements.reduce((total, movement) => {
    return getMovementType(movement) === 'out'
      ? total + Number(movement.quantity || 0)
      : total
  }, 0)

  const chartData = useMemo(() => {
    const months = []
    const now = new Date()

    for (let i = 5; i >= 0; i--) {
      const date = new Date(now.getFullYear(), now.getMonth() - i, 1)

      months.push({
        key: `${date.getFullYear()}-${date.getMonth()}`,
        month: date.toLocaleDateString('en', { month: 'short' }),
        received: 0,
        issued: 0,
      })
    }

    movements.forEach((movement) => {
      if (!movement.created_at) return

      const date = new Date(movement.created_at)

      if (Number.isNaN(date.getTime())) return

      const key = `${date.getFullYear()}-${date.getMonth()}`
      const month = months.find((item) => item.key === key)

      if (!month) return

      const quantity = Number(movement.quantity || 0)
      const type = getMovementType(movement)

      if (type === 'in') month.received += quantity
      if (type === 'out') month.issued += quantity
    })

    return months
  }, [movements])

  const lowStockItems = report?.low_stock || []

  const recentActivities = [...movements]
    .sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0))
    .slice(0, 5)

  return (
    <div className="dashboard-page">
      <div
        className="dashboard-hero"
        style={{ backgroundImage: `url(${warehouseBg})` }}
      >
        <div className="hero-content">
          <p className="eyebrow">OVERVIEW</p>
          <h1>Welcome to StockFlow</h1>
          <p className="page-subtitle">
            Here's what's happening with your inventory today.
          </p>
        </div>

        <div className="date-button">
          <Clock size={16} />
          Live inventory
        </div>
      </div>

      {error && (
        <div className="dashboard-error">
          {error}
        </div>
      )}

      <div className="flex flex-wrap justify-between gap-3 py-3 text-blue-800 font-semibold">
        <Link to="/movements">Record stock movement</Link>
        <Link to="/notifications">Notifications and inventory alerts</Link>
        <Link to="/reports">Reports and exports</Link>
      </div>
      <div className="stats-grid">
        <StatCard
          title="Total Products"
          value={summary.total_active_items}
          description="Active inventory items"
          icon={Package}
          color="#2563eb"
          background="#eff6ff"
        />

        <StatCard
          title="Total Stock"
          value={summary.total_stock_quantity}
          description="Units across all batches"
          icon={Boxes}
          color="#08916b"
          background="#e8f8f2"
        />

        <StatCard
          title="Low Stock Items"
          value={summary.low_stock_items}
          description="Products needing attention"
          icon={AlertTriangle}
          color="#d97706"
          background="#fff7e8"
        />

        <StatCard
          title="Stock Movements"
          value={movements.length}
          description="Recorded inventory transactions"
          icon={TrendingUp}
          color="#7c3aed"
          background="#f3edff"
        />
      </div>

      {loading ? (
        <div className="panel dashboard-message">
          Loading your inventory information...
        </div>
      ) : (
        <>
          <div className="dashboard-grid">
            <section className="panel stock-chart-panel">
              <div className="panel-heading">
                <div>
                  <h3>Stock Movement Trends</h3>
                  <p>Received and issued quantities over the last six months</p>
                </div>

                <button className="icon-button" aria-label="More options">
                  <MoreHorizontal size={20} />
                </button>
              </div>

              <div className="chart-legend">
                <span className="legend-dot" />
                Received
                <span className="legend-dot issued-legend" />
                Issued
              </div>

              <div className="stock-chart">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData}>
                    <defs>
                      <linearGradient id="receivedGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#3478f6" stopOpacity={0.22} />
                        <stop offset="100%" stopColor="#3478f6" stopOpacity={0.01} />
                      </linearGradient>

                      <linearGradient id="issuedGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#e47732" stopOpacity={0.18} />
                        <stop offset="100%" stopColor="#e47732" stopOpacity={0.01} />
                      </linearGradient>
                    </defs>

                    <CartesianGrid
                      strokeDasharray="3 3"
                      vertical={false}
                      stroke="#edf0f5"
                    />

                    <XAxis
                      dataKey="month"
                      axisLine={false}
                      tickLine={false}
                      tick={{ fill: '#8792a5', fontSize: 12 }}
                    />

                    <YAxis
                      axisLine={false}
                      tickLine={false}
                      tick={{ fill: '#8792a5', fontSize: 12 }}
                    />

                    <Tooltip />

                    <Area
                      type="monotone"
                      dataKey="received"
                      name="Received"
                      stroke="#3478f6"
                      strokeWidth={2}
                      fill="url(#receivedGradient)"
                    />

                    <Area
                      type="monotone"
                      dataKey="issued"
                      name="Issued"
                      stroke="#e47732"
                      strokeWidth={2}
                      fill="url(#issuedGradient)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </section>

            <section className="panel movement-panel">
              <div className="panel-heading">
                <div>
                  <h3>Stock Movement</h3>
                  <p>Total recorded quantities</p>
                </div>

                <button className="icon-button" aria-label="More options">
                  <MoreHorizontal size={20} />
                </button>
              </div>

              <div className="movement-summary">
                <div>
                  <span className="movement-icon received">
                    <ArrowDownToLine size={18} />
                  </span>

                  <div>
                    <p>Stock received</p>
                    <h3>{formatNumber(receivedQuantity)}</h3>
                  </div>
                </div>

                <div>
                  <span className="movement-icon issued">
                    <ArrowUpFromLine size={18} />
                  </span>

                  <div>
                    <p>Stock issued</p>
                    <h3>{formatNumber(issuedQuantity)}</h3>
                  </div>
                </div>
              </div>
            </section>
          </div>

          <div className="dashboard-grid bottom-grid">
            <section className="panel">
              <div className="panel-heading">
                <div>
                  <h3>Recent Activity</h3>
                  <p>Latest inventory transactions</p>
                </div>
              </div>

              <div className="activity-list">
                {recentActivities.length === 0 ? (
                  <p className="dashboard-empty">No inventory transactions recorded yet.</p>
                ) : (
                  recentActivities.map((activity) => {
                    const type = getMovementType(activity)

                    return (
                      <div className="activity-row" key={`${activity.transaction_id}-${activity.reference_number}`}>
                        <span className={`activity-icon ${type}`}>
                          {type === 'in' ? (
                            <ArrowDownToLine size={17} />
                          ) : type === 'out' ? (
                            <ArrowUpFromLine size={17} />
                          ) : (
                            <ArrowLeftRight size={17} />
                          )}
                        </span>

                        <div className="activity-details">
                          <strong>{activity.item_name || 'Inventory transaction'}</strong>
                          <span>
                            {activity.movement_type || activity.transaction_type || 'Stock movement'}
                            {activity.reference_number ? ` · ${activity.reference_number}` : ''}
                          </span>
                        </div>

                        <div className="activity-meta">
                          <strong className={type}>
                            {formatNumber(activity.quantity)} {activity.unit || 'units'}
                          </strong>
                          <span>{formatTime(activity.created_at)}</span>
                        </div>
                      </div>
                    )
                  })
                )}
              </div>
            </section>

            <section className="panel">
              <div className="panel-heading">
                <div>
                  <h3>Low Stock Alerts</h3>
                  <p>Products below minimum quantity</p>
                </div>

                <span className="alert-count">
                  {lowStockItems.length} alerts
                </span>
              </div>

              <div className="low-stock-list">
                {lowStockItems.length === 0 ? (
                  <p className="dashboard-empty">No low-stock products. Your inventory is looking good.</p>
                ) : (
                  lowStockItems.slice(0, 5).map((item) => (
                    <div className="low-stock-row" key={item.item_id}>
                      <div className="product-placeholder">
                        <Package size={20} />
                      </div>

                      <div className="low-stock-details">
                        <strong>{item.item_name}</strong>
                        <span>{item.sku}</span>

                        <div className="stock-progress">
                          <div
                            style={{
                              width: `${Math.min(
                                (Number(item.quantity_available) /
                                  Math.max(Number(item.reorder_point), 1)) * 100,
                                100
                              )}%`,
                            }}
                          />
                        </div>
                      </div>

                      <div className="stock-quantity">
                        <strong>{formatNumber(item.quantity_available)}</strong>
                        <span>Min: {formatNumber(item.reorder_point)}</span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </section>
          </div>

          <p className="demo-note">
            Dashboard information is retrieved from your live inventory database.
          </p>
        </>
      )}
    </div>
  )
}

export default Dashboard
