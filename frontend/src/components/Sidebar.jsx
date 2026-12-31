
import { NavLink } from 'react-router-dom'
import { useAuth } from '../context/useAuth'
import {
  LayoutDashboard,
  Package,
  Users,
  Boxes,
  ClipboardList,
  ArrowLeftRight,
  BarChart3,
  MapPin, Truck, CalendarClock,
  ScanBarcode,
  Bell,
  LogOut,
  Warehouse,
} from 'lucide-react'

function Sidebar() {
  const { user, logout } = useAuth()

  const links = [
    { name: 'Dashboard', path: '/', icon: LayoutDashboard },
    { name: 'Items Catalog', path: '/items', icon: Package, permission: true },
    { name: 'Locations', path: '/locations', icon: MapPin },
    { name: 'Suppliers / Donors', path: '/suppliers', icon: Truck, permission: true },
    { name: 'Batches & Expiry', path: '/batches', icon: CalendarClock },
    { name: 'Inventory', path: '/inventory', icon: Boxes },
    { name: 'Movements', path: '/movements', icon: ScanBarcode },
    { name: 'Stock Adjustments', path: '/adjustments', icon: ClipboardList },
    { name: 'Requests', path: '/requests', icon: ClipboardList },
    { name: 'Transfers', path: '/transfers', icon: ArrowLeftRight },
    { name: 'Notifications', path: '/notifications', icon: Bell },
    { name: 'Reports', path: '/reports', icon: BarChart3 },
    { name: 'Users', path: '/users', icon: Users, admin: true },
  ]

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="sidebar-logo">
          <Warehouse size={23} />
        </div>
        <div>
          <h2>StockFlow</h2>
          <span>INVENTORY SYSTEM</span>
        </div>
      </div>

      <div className="sidebar-section-label">WORKSPACE</div>

      <nav className="sidebar-nav">
        {links.map((link) => {
          if (link.permission && !user?.can_edit_master_data) return null
          if (link.admin && user?.role_name?.toLowerCase() !== 'admin') return null

          const Icon = link.icon

          return (
            <NavLink
              key={link.path}
              to={link.path}
              end={link.path === '/'}
              className={({ isActive }) =>
                `sidebar-link ${isActive ? 'active' : ''}`
              }
            >
              <Icon size={19} />
              <span>{link.name}</span>
            </NavLink>
          )
        })}
      </nav>

      <div className="sidebar-bottom">
        <div className="sidebar-user">
          <div className="user-avatar">
            {user?.full_name?.charAt(0)?.toUpperCase() || 'U'}
          </div>
          <div className="user-info">
            <strong>{user?.full_name || 'User'}</strong>
            <span>{user?.role_name || 'Staff'}</span>
          </div>
        </div>

        <button className="logout-button" onClick={logout}>
          <LogOut size={18} />
          <span>Sign out</span>
        </button>
      </div>
    </aside>
  )
}

export default Sidebar
