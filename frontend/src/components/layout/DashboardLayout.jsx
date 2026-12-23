import Sidebar from '../Sidebar'

export default function DashboardLayout({ children }) {
  return (
    <div className="min-h-screen bg-slate-100 md:flex">
      <Sidebar />

      <main className="flex-1 min-w-0 p-4 md:p-8">
        {children}
      </main>
    </div>
  )
}
