import React, { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Activity,
  AlertTriangle,
  BarChart3,
  BedDouble,
  Bell,
  Building2,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Compass,
  FileSpreadsheet,
  FileText,
  Gauge,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Menu,
  Settings,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  UserCheck,
  Users,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import api from '../api/client'

const NAV_GROUPS = [
  {
    label: 'Overview',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
      { to: '/alerts', label: 'Alerts', icon: Bell, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
    ],
  },
  {
    label: 'Hotel Operations',
    items: [
      { to: '/hotels', label: 'Hotels', icon: Building2, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
      { to: '/rooms', label: 'Rooms', icon: BedDouble, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
      { to: '/bookings', label: 'Bookings', icon: CalendarDays, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
      { to: '/guests', label: 'Guests', icon: Users, roles: ['super_admin', 'hotel_manager', 'hotel_staff'] },
      { to: '/room-recommendations', label: 'Room Recommendations', icon: Sparkles, roles: ['super_admin', 'hotel_manager', 'hotel_staff'] },
    ],
  },
  {
    label: 'ML & Risk Intelligence',
    items: [
      { to: '/predict', label: 'Cancellation Prediction', icon: Gauge, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
      { to: '/risk-analysis', label: 'Booking Risk Analysis', icon: ShieldAlert, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
      { to: '/batch-prediction', label: 'Batch Prediction', icon: FileSpreadsheet, roles: ['super_admin', 'hotel_manager', 'data_analyst'] },
      { to: '/explanations', label: 'Prediction Explanation', icon: Lightbulb, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
      { to: '/noshow-prediction', label: 'No-Show Prediction', icon: UserCheck, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
      { to: '/cancellation-prevention', label: 'Cancellation Prevention', icon: AlertTriangle, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
    ],
  },
  {
    label: 'Forecasting & BI',
    items: [
      { to: '/occupancy-forecast', label: 'Occupancy Forecast', icon: Activity, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
      { to: '/revenue-analytics', label: 'Revenue Analytics', icon: TrendingUp, roles: ['super_admin', 'hotel_manager', 'data_analyst'] },
      { to: '/seasonal-demand', label: 'Seasonal Demand', icon: Compass, roles: ['super_admin', 'hotel_manager', 'data_analyst'] },
      { to: '/reports', label: 'Reports', icon: FileText, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
    ],
  },
  {
    label: 'Administration',
    items: [
      { to: '/model-performance', label: 'Model Performance', icon: BarChart3, roles: ['super_admin', 'hotel_manager', 'data_analyst'] },
      { to: '/users', label: 'User Management', icon: Users, roles: ['super_admin'] },
      { to: '/settings', label: 'Settings', icon: Settings, roles: ['super_admin', 'hotel_manager', 'hotel_staff', 'data_analyst'] },
    ],
  },
]

const PAGE_TITLES = {
  '/dashboard': 'Operations Dashboard',
  '/alerts': 'Operational Alerts',
  '/hotels': 'Hotels',
  '/rooms': 'Room Inventory',
  '/bookings': 'Bookings',
  '/guests': 'Guests',
  '/room-recommendations': 'Room Recommendations',
  '/predict': 'Cancellation Prediction',
  '/risk-analysis': 'Booking Risk Analysis',
  '/batch-prediction': 'Batch CSV Prediction',
  '/explanations': 'Prediction Explanation',
  '/noshow-prediction': 'No-Show Prediction',
  '/cancellation-prevention': 'Cancellation Prevention',
  '/occupancy-forecast': 'Occupancy Forecast',
  '/revenue-analytics': 'Revenue Analytics',
  '/seasonal-demand': 'Seasonal Demand',
  '/reports': 'Reports & Exports',
  '/model-performance': 'Model Performance',
  '/users': 'User Management',
  '/settings': 'Settings',
}

export default function Layout() {
  const { user, roleName, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [unreadAlerts, setUnreadAlerts] = useState(0)

  useEffect(() => {
    setMobileOpen(false)
    const matched = Object.keys(PAGE_TITLES).find((p) => location.pathname.startsWith(p))
    document.title = `${matched ? PAGE_TITLES[matched] : 'Workspace'} | StaySense AI`
  }, [location.pathname])

  useEffect(() => {
    api
      .get('/alerts?is_read=false')
      .then((res) => setUnreadAlerts(res.data?.length || 0))
      .catch(() => {})
  }, [location.pathname])

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const currentBreadcrumb = Object.entries(PAGE_TITLES).find(([path]) =>
    location.pathname.startsWith(path)
  )?.[1] || 'Booking Details'

  return (
    <div className="flex min-h-screen bg-ivory-50 text-slateink-900">
      <a href="#page-main-heading" className="skip-link visually-hidden">
        Skip to main content
      </a>

      {/* Mobile overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slateink-900/30 lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex flex-col border-r border-ivory-200 bg-white transition-all duration-150 lg:static ${
          collapsed ? 'w-16' : 'w-64'
        } ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        <div className="flex h-14 items-center justify-between border-b border-ivory-200 px-3.5">
          <Link to="/dashboard" className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-sage-600 text-sm font-bold text-white">
              S
            </div>
            {!collapsed && (
              <div className="truncate">
                <div className="text-sm font-semibold tracking-tight text-slateink-900">StaySense AI</div>
                <div className="text-[11px] text-slateink-500">Hospitality Intelligence</div>
              </div>
            )}
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((v) => !v)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden rounded p-1 text-slateink-500 hover:bg-ivory-100 lg:block"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation menu"
            className="rounded p-1 text-slateink-500 hover:bg-ivory-100 lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav aria-label="Primary" className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4">
          {NAV_GROUPS.map((group) => {
            const visibleItems = group.items.filter((item) => item.roles.includes(roleName))
            if (!visibleItems.length) return null
            return (
              <div key={group.label}>
                {!collapsed && (
                  <div className="mb-1.5 px-2.5 text-[11px] font-semibold uppercase tracking-wider text-slateink-400">
                    {group.label}
                  </div>
                )}
                <ul className="space-y-0.5">
                  {visibleItems.map((item) => {
                    const Icon = item.icon
                    return (
                      <li key={item.to}>
                        <NavLink
                          to={item.to}
                          title={collapsed ? item.label : undefined}
                          className={({ isActive }) =>
                            `flex items-center gap-2.5 rounded-md px-2.5 py-2 text-xs font-medium transition-colors ${
                              isActive
                                ? 'bg-sage-50 text-sage-700 font-semibold'
                                : 'text-slateink-700 hover:bg-ivory-100 hover:text-slateink-900'
                            }`
                          }
                        >
                          <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                          {!collapsed && <span className="truncate">{item.label}</span>}
                          {!collapsed && item.to === '/alerts' && unreadAlerts > 0 && (
                            <span className="ml-auto rounded-full bg-crimson-50 px-1.5 py-0.5 text-[10px] font-semibold text-crimson-600 tabular-nums">
                              {unreadAlerts}
                            </span>
                          )}
                        </NavLink>
                      </li>
                    )
                  })}
                </ul>
              </div>
            )
          })}
        </nav>

        <div className="border-t border-ivory-200 p-3">
          {!collapsed && user && (
            <div className="mb-2.5 rounded-md bg-ivory-50 px-2.5 py-2">
              <div className="truncate text-xs font-semibold text-slateink-900">{user.full_name}</div>
              <div className="truncate text-[11px] text-slateink-500">
                {user.role?.display_name}
                {user.assigned_hotel_name ? ` · ${user.assigned_hotel_name}` : ''}
              </div>
            </div>
          )}
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-md border border-ivory-200 px-2.5 py-1.5 text-xs font-medium text-slateink-700 hover:bg-ivory-100"
          >
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-ivory-200 bg-white/95 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="rounded p-1.5 text-slateink-700 hover:bg-ivory-100 lg:hidden"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-slateink-500">
              <Link to="/dashboard" className="hover:text-slateink-900">
                StaySense AI
              </Link>
              <span aria-hidden="true">/</span>
              <span className="font-medium text-slateink-900">{currentBreadcrumb}</span>
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <Link
              to="/alerts"
              className="relative rounded-md border border-ivory-200 px-2.5 py-1.5 text-xs font-medium text-slateink-700 hover:bg-ivory-100"
            >
              <span className="flex items-center gap-1.5">
                <Bell className="h-3.5 w-3.5 text-slateink-500" aria-hidden="true" />
                <span className="hidden sm:inline">Alerts</span>
                {unreadAlerts > 0 && (
                  <span className="rounded-full bg-crimson-600 px-1.5 text-[10px] font-semibold text-white tabular-nums">
                    {unreadAlerts}
                  </span>
                )}
              </span>
            </Link>
            <Link
              to="/predict"
              className="rounded-md bg-sage-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sage-700"
            >
              Score Booking
            </Link>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
