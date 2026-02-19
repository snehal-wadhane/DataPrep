import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import {
  LayoutDashboard, Database, Upload, TrendingUp,
  FileText, LogOut, Menu, X, ChevronRight, Bell, User
} from 'lucide-react'
import { useAuthStore } from '../store/auth'
import clsx from 'clsx'

const NAV = [
  { to: '/dashboard',        icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/datasets',         icon: Database,         label: 'Datasets' },
  { to: '/datasets/upload',  icon: Upload,            label: 'Upload' },
  { to: '/estimations',      icon: TrendingUp,        label: 'Estimations' },
  { to: '/reports',          icon: FileText,          label: 'Reports' },
]

export default function Layout() {
  const [collapsed, setCollapsed] = useState(false)
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="flex h-screen bg-ink-800 overflow-hidden">
      {/* Sidebar */}
      <aside className={clsx(
        'flex flex-col bg-ink-700 border-r border-ink-600 transition-all duration-200',
        collapsed ? 'w-14' : 'w-56'
      )}>
        {/* Logo */}
        <div className="flex items-center gap-3 px-3 h-14 border-b border-ink-600">
          <div className="w-8 h-8 rounded bg-teal flex items-center justify-center flex-shrink-0">
            <span className="text-ink-800 font-display font-bold text-sm">AI</span>
          </div>
          {!collapsed && (
            <span className="font-display text-teal text-sm leading-tight">
              DataPrep<br />
              <span className="text-xs text-ink-300 font-sans">Platform</span>
            </span>
          )}
        </div>

        {/* Nav */}
        <nav className="flex-1 py-3 flex flex-col gap-0.5 px-2">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/dashboard'}
              className={({ isActive }) => clsx(
                'flex items-center gap-3 px-2 py-2 rounded text-sm font-medium transition-colors duration-100',
                isActive
                  ? 'bg-teal/10 text-teal border border-teal/20'
                  : 'text-ink-200 hover:text-white hover:bg-ink-600'
              )}
            >
              <Icon size={16} className="flex-shrink-0" />
              {!collapsed && <span>{label}</span>}
            </NavLink>
          ))}
        </nav>

        {/* User / collapse */}
        <div className="border-t border-ink-600 p-2 space-y-1">
          {!collapsed && (
            <div className="px-2 py-1.5 rounded bg-ink-600 flex items-center gap-2">
              <div className="w-6 h-6 rounded-full bg-teal/20 border border-teal/30 flex items-center justify-center">
                <User size={12} className="text-teal" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-xs font-medium truncate">{user?.full_name}</p>
                <p className="text-xs text-ink-300 capitalize">{user?.role}</p>
              </div>
            </div>
          )}
          <button
            onClick={handleLogout}
            className="btn-ghost w-full justify-start text-xs py-1.5"
          >
            <LogOut size={14} />
            {!collapsed && 'Logout'}
          </button>
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="btn-ghost w-full justify-start text-xs py-1.5"
          >
            {collapsed ? <ChevronRight size={14} /> : <Menu size={14} />}
            {!collapsed && 'Collapse'}
          </button>
        </div>
      </aside>

      {/* Main */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Topbar */}
        <header className="h-14 bg-ink-700 border-b border-ink-600 flex items-center justify-between px-6">
          <div className="text-sm text-ink-200 font-mono">
            AI DataPrep Platform <span className="text-teal">v1.0</span>
          </div>
          <div className="flex items-center gap-3">
            <button className="btn-ghost py-1.5 px-2 relative">
              <Bell size={16} />
            </button>
            <div className="text-xs text-ink-300 font-mono">
              {user?.email}
            </div>
          </div>
        </header>

        {/* Content */}
        <main className="flex-1 overflow-auto">
          <div className="max-w-screen-xl mx-auto p-6 animate-fade-in">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
