import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import { Menu, LogOut, X } from 'lucide-react'
import { navigation } from '../navigation'
import { useAuth } from '../context/useAuth'

export default function Sidebar() {
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)

  return (
    <aside className="md:w-64 md:shrink-0 md:min-h-screen bg-[#142B4A] text-white flex flex-col">
      <div className="flex items-center justify-between p-4 md:p-6 border-b border-white/10">
        <h1 className="text-lg font-bold">INVENTORY TRACKER</h1>
        <button aria-label="Toggle navigation" aria-expanded={open} aria-controls="sidebar"
          className="md:hidden p-2" onClick={() => setOpen(!open)}>
          {open ? <X /> : <Menu />}
        </button>
      </div>
      <div id="sidebar" className={`${open ? 'flex' : 'hidden'} md:flex flex-col flex-1`}>
        <div className="px-6 py-5 border-b border-white/10">
          <p className="font-semibold">{user?.full_name}</p>
          <p className="text-sm text-blue-200 capitalize">
            {user?.role_name}
          </p>
        </div>

        <nav className="flex-1 p-4 space-y-2">
          {navigation
            .filter(link => !link.allowed || link.allowed(user))
            .map(link => {
              const Icon = link.icon

              return (
                <NavLink
                  key={link.path}
                  to={link.path}
                  onClick={() => setOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-lg px-4 py-3 transition ${
                      isActive
                        ? 'bg-white text-[#142B4A] font-semibold'
                        : 'text-blue-100 hover:bg-white/10'
                    }`
                  }
                >
                  <Icon size={19} />
                  {link.label}
                </NavLink>
              )
            })}
        </nav>

        <div className="p-4 border-t border-white/10">
          <button
            onClick={logout}
            className="flex items-center gap-3 w-full px-4 py-3 rounded-lg text-blue-100 hover:bg-white/10"
          >
            <LogOut size={19} />
            Logout
          </button>
        </div>
      </div>
    </aside>
  )
}
