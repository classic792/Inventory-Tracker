
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

function Sidebar() {
  const { user, logout } = useAuth()

  return (
    <aside className="sidebar">
      <h2>Inventory Tracker</h2>

      <nav>
        <Link to="/">Dashboard</Link>

        {user?.can_edit_master_data && (
          <Link to="/items">Manage Items</Link>
        )}

        {user?.role_name?.toLowerCase() === 'admin' && (
          <Link to="/users">Manage Users</Link>
        )}
      </nav>

      <button onClick={logout}>Logout</button>
    </aside>
  )
}

export default Sidebar
