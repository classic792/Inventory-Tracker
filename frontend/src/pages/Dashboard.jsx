import { useEffect, useState } from 'react'

import {
  Package,
  Boxes,
  AlertTriangle,
  CalendarClock,
  ArrowUpRight,
} from 'lucide-react'
import { useAuth } from '../context/useAuth'
import api from '../services/api'

export default function Dashboard() {
  const { user } = useAuth()

  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const fetchDashboardStats = async () => {
      try {
        const response = await api.get('/api/dashboard/stats')
        setStats(response.data)
      } catch (err) {
        console.error('Dashboard statistics error:', err)
        setError('Unable to load dashboard statistics.')
      } finally {
        setLoading(false)
      }
    }

    fetchDashboardStats()
  }, [])

  const dashboardStats = [
    {
      title: 'Total Items',
      value: stats?.total_items,
      icon: Package,
      description: 'Active items registered',
    },
    {
      title: 'Stock Available',
      value: stats?.total_stock,
      icon: Boxes,
      description: 'Units in inventory',
    },
    {
      title: 'Low Stock Items',
      value: stats?.low_stock_items,
      icon: AlertTriangle,
      description: 'Require attention',
    },
    {
      title: 'Inventory Value',
      value: stats?.inventory_value,
      icon: CalendarClock,
      description: 'Current stock value',
    },
  ]

  return (
    <>
      <div className="space-y-8">
        <div>
          <p className="text-sm text-slate-500">
            Inventory Management / Dashboard
          </p>

          <h1 className="text-3xl font-bold text-slate-800 mt-2">
            Welcome, {user?.full_name}
          </h1>

          <p className="text-slate-500 mt-1">
            Here's an overview of your inventory operations.
          </p>
        </div>

        {error && (
          <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-4">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          {dashboardStats.map((stat) => {
            const Icon = stat.icon

            return (
              <div
                key={stat.title}
                className="bg-white rounded-xl p-6 shadow-sm border border-slate-200"
              >
                <div className="flex items-center justify-between">
                  <div className="p-3 rounded-lg bg-blue-50 text-[#142B4A]">
                    <Icon size={23} />
                  </div>

                  <ArrowUpRight className="text-slate-400" size={20} />
                </div>

                <p className="text-slate-500 text-sm mt-5">
                  {stat.title}
                </p>

                <h2 className="text-3xl font-bold text-slate-800 mt-1">
                  {loading
                    ? '...'
                    : stat.value?.toLocaleString() ?? '0'}
                </h2>

                <p className="text-xs text-slate-400 mt-2">
                  {stat.description}
                </p>
              </div>
            )
          })}
        </div>

        <div className="bg-white rounded-xl p-6 shadow-sm border border-slate-200">
          <h2 className="text-lg font-semibold text-slate-800">
            Inventory Overview
          </h2>

          <p className="text-sm text-slate-500 mt-2">
            {loading
              ? 'Loading your inventory statistics...'
              : `You have ${stats?.expiring_batches ?? 0} batch(es) expiring within the next 30 days.`}
          </p>
        </div>
      </div>
    </>
  )
}
