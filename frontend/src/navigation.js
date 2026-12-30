import { LayoutDashboard, Package, ArrowLeftRight, ClipboardList, Truck, Users } from 'lucide-react'

const editor = user => user.can_edit_master_data === true
const admin = user => user.role_name?.toLowerCase() === 'admin'

export const navigation = [
  { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/transactions', label: 'Stock Transactions', icon: ArrowLeftRight },
  { path: '/adjustments', label: 'Stock Adjustments', icon: ClipboardList },
  { path: '/items', label: 'Items', icon: Package, allowed: editor },
  { path: '/suppliers', label: 'Suppliers', icon: Truck, allowed: editor },
  { path: '/users', label: 'User Management', icon: Users, allowed: admin },
]
