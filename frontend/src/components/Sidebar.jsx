import { useState, useEffect } from 'react'
import { NavLink } from 'react-router-dom'
import {
  Home, Stethoscope, BarChart3, MapPin, Users, Activity,
  ClipboardList, Menu, X, Wifi, WifiOff, LogOut, ChevronDown,
  Bluetooth, Video, UploadCloud, ShieldCheck
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { ROLES } from '../roles'

const ALL_NAV = [
  { path: '/',           icon: Home,          label: 'Dashboard',          access: 'all' },
  { path: '/assess',     icon: Stethoscope,   label: 'Patient Assessment', access: ['CHW', 'DOCTOR'] },
  { path: '/devices',    icon: Bluetooth,     label: 'Device Capture',     access: ['CHW', 'DOCTOR'] },
  { path: '/records',    icon: ClipboardList, label: 'Patient Records',    access: 'all' },
  { path: '/facilities', icon: MapPin,        label: 'Facility Finder',    access: 'all' },
  { path: '/referrals',  icon: Video,         label: 'Referrals',          access: ['CHW', 'DOCTOR', 'ADMIN'] },
  { path: '/sync',       icon: UploadCloud,   label: 'Offline Sync',       access: ['CHW', 'DOCTOR'] },
  { path: '/compliance', icon: ShieldCheck,   label: 'Compliance',         access: ['DOCTOR', 'ADMIN'] },
  { path: '/analytics',  icon: BarChart3,     label: 'Analytics',          access: ['DOCTOR', 'ADMIN'] },
  { path: '/population', icon: Users,         label: 'Population Health',  access: ['DOCTOR', 'ADMIN'] },
]

function useOnlineStatus() {
  const [online, setOnline] = useState(navigator.onLine)
  useEffect(() => {
    const on  = () => setOnline(true)
    const off = () => setOnline(false)
    window.addEventListener('online',  on)
    window.addEventListener('offline', off)
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off) }
  }, [])
  return online
}

const ROLE_COLORS = { CHW: 'text-sky-400 bg-sky-500/10', DOCTOR: 'text-purple-400 bg-purple-500/10', ADMIN: 'text-amber-400 bg-amber-500/10' }

export default function Sidebar() {
  const { user, logout } = useAuth()
  const online = useOnlineStatus()
  const [open, setOpen] = useState(false)
  const [showUser, setShowUser] = useState(false)

  const role  = user?.role || 'CHW'
  const navItems = ALL_NAV.filter(n =>
    n.access === 'all' || n.access.includes(role)
  )

  const sidebarContent = (
    <div className="flex flex-col h-full">
      {/* Logo */}
      <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-sky-500 flex items-center justify-center flex-shrink-0">
            <Activity size={16} className="text-white" />
          </div>
          <div>
            <p className="text-white font-bold text-sm leading-tight">AarogyaAI</p>
            <p className="text-slate-500 text-xs">AP Health Platform</p>
          </div>
        </div>
        {/* Offline indicator */}
        <div className={`flex items-center gap-1 text-xs font-medium px-2 py-1 rounded-lg ${
          online ? 'text-emerald-400 bg-emerald-500/10' : 'text-red-400 bg-red-500/10'
        }`}>
          {online ? <Wifi size={11} /> : <WifiOff size={11} />}
          <span className="hidden sm:inline">{online ? 'Online' : 'Offline'}</span>
        </div>
      </div>

      {/* User chip */}
      {user && (
        <div className="px-4 py-3 border-b border-slate-800">
          <button
            onClick={() => setShowUser(!showUser)}
            className="w-full flex items-center gap-2 text-left"
          >
            <div className={`w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold flex-shrink-0 ${ROLE_COLORS[role]}`}>
              {user.name?.[0]?.toUpperCase() || 'U'}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-slate-200 text-xs font-medium truncate">{user.name}</p>
              <p className="text-slate-500 text-xs truncate">{ROLES[role]?.label}</p>
            </div>
            <ChevronDown size={12} className={`text-slate-500 transition-transform ${showUser ? 'rotate-180' : ''}`} />
          </button>
          {showUser && (
            <div className="mt-2 space-y-1">
              {user.facility && <p className="text-slate-500 text-xs px-1">{user.facility}</p>}
              <button
                onClick={logout}
                className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-red-400 hover:bg-red-500/10 transition-colors"
              >
                <LogOut size={12} /> Sign out
              </button>
            </div>
          )}
        </div>
      )}

      {/* Nav */}
      <nav className="flex-1 p-3 space-y-0.5 overflow-y-auto">
        {navItems.map(({ path, icon: Icon, label }) => (
          <NavLink
            key={path}
            to={path}
            end={path === '/'}
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                isActive
                  ? 'bg-sky-500/15 text-sky-400 border border-sky-500/25'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800'
              }`
            }
          >
            <Icon size={16} />
            {label}
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="p-3 border-t border-slate-800">
        <div className="bg-slate-800/60 rounded-xl p-3 text-center">
          <p className="text-slate-500 text-xs">Govt. of Andhra Pradesh</p>
          <p className="text-slate-600 text-xs mt-0.5">DPDP Act 2023 Compliant</p>
        </div>
      </div>
    </div>
  )

  return (
    <>
      {/* Mobile hamburger button */}
      <button
        onClick={() => setOpen(true)}
        className="lg:hidden fixed top-4 left-4 z-50 w-9 h-9 bg-slate-900 border border-slate-700 rounded-xl flex items-center justify-center text-slate-400 hover:text-white"
      >
        <Menu size={18} />
      </button>

      {/* Mobile overlay */}
      {open && (
        <div className="lg:hidden fixed inset-0 z-40 bg-black/60 backdrop-blur-sm" onClick={() => setOpen(false)} />
      )}

      {/* Mobile drawer */}
      <div className={`lg:hidden fixed top-0 left-0 h-full w-64 z-50 bg-slate-900 border-r border-slate-800 transform transition-transform duration-200 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
        <button onClick={() => setOpen(false)} className="absolute top-4 right-4 w-7 h-7 flex items-center justify-center text-slate-500 hover:text-white">
          <X size={16} />
        </button>
        {sidebarContent}
      </div>

      {/* Desktop sidebar */}
      <aside className="hidden lg:flex flex-col w-60 min-h-screen bg-slate-900 border-r border-slate-800 flex-shrink-0">
        {sidebarContent}
      </aside>
    </>
  )
}
