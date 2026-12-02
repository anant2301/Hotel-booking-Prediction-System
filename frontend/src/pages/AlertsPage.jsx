import React, { useEffect, useState } from 'react'
import { CheckCheck, RefreshCw } from 'lucide-react'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, LoadingState, PageHeader } from '../components/UI'

export default function AlertsPage() {
  const [alerts, setAlerts] = useState([])
  const [filters, setFilters] = useState({ priority: '', alert_type: '', is_read: '' })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadAlerts = async () => {
    setLoading(true)
    setError('')
    try {
      const params = {}
      if (filters.priority) params.priority = filters.priority
      if (filters.alert_type) params.alert_type = filters.alert_type
      if (filters.is_read !== '') params.is_read = filters.is_read
      const res = await api.get('/alerts', { params })
      setAlerts(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAlerts()
  }, [filters.priority, filters.alert_type, filters.is_read])

  const markRead = async (id) => {
    await api.patch(`/alerts/${id}/read`)
    loadAlerts()
  }

  const markAllRead = async () => {
    await api.post('/alerts/mark-all-read')
    loadAlerts()
  }

  const scanAlerts = async () => {
    await api.post('/alerts/scan')
    loadAlerts()
  }

  return (
    <div>
      <PageHeader
        title="Operational Alerts"
        description="Automated risk notifications, upcoming arrival warnings, room maintenance, and demand threshold alerts."
        actions={
          <div className="flex gap-2">
            <button type="button" onClick={scanAlerts} className="inline-flex items-center gap-1.5 rounded-md border border-ivory-300 bg-white px-3 py-1.5 text-xs font-medium hover:bg-ivory-100">
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Scan Operations
            </button>
            <button type="button" onClick={markAllRead} className="inline-flex items-center gap-1.5 rounded-md bg-sage-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sage-700">
              <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Mark All Read
            </button>
          </div>
        }
      />
      <ErrorBanner error={error} />

      <div className="mb-4 grid grid-cols-1 gap-3 rounded-lg border border-ivory-200 bg-white p-4 sm:grid-cols-3">
        <div>
          <label htmlFor="al-p" className="block text-xs font-medium text-slateink-700">Priority</label>
          <select id="al-p" value={filters.priority} onChange={(e) => setFilters({ ...filters, priority: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
            <option value="">All Priorities</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
        <div>
          <label htmlFor="al-t" className="block text-xs font-medium text-slateink-700">Type</label>
          <select id="al-t" value={filters.alert_type} onChange={(e) => setFilters({ ...filters, alert_type: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
            <option value="">All Types</option>
            <option value="high_cancellation_risk">High Cancellation Risk</option>
            <option value="high_noshow_risk">No-Show Risk</option>
            <option value="upcoming_arrival">Upcoming Arrival</option>
            <option value="booking_status_change">Status Change</option>
            <option value="room_maintenance">Room Maintenance</option>
            <option value="low_occupancy">Low Occupancy</option>
            <option value="high_demand">High Demand</option>
          </select>
        </div>
        <div>
          <label htmlFor="al-r" className="block text-xs font-medium text-slateink-700">Read State</label>
          <select id="al-r" value={filters.is_read} onChange={(e) => setFilters({ ...filters, is_read: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
            <option value="">All</option>
            <option value="false">Unread Only</option>
            <option value="true">Read Only</option>
          </select>
        </div>
      </div>

      {loading ? (
        <LoadingState />
      ) : alerts.length === 0 ? (
        <div className="rounded-lg border border-ivory-200 bg-white p-8 text-center text-xs text-slateink-500">
          No alerts match the selected filters.
        </div>
      ) : (
        <ul className="space-y-2.5">
          {alerts.map((a) => (
            <li
              key={a.id}
              className={`flex flex-col justify-between gap-3 rounded-lg border px-4 py-3 sm:flex-row sm:items-center ${
                a.is_read ? 'border-ivory-200 bg-white opacity-75' : 'border-ivory-300 bg-white shadow-sm'
              }`}
            >
              <div>
                <div className="flex items-center gap-2">
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                      a.priority === 'high'
                        ? 'bg-crimson-50 text-crimson-600'
                        : a.priority === 'medium'
                        ? 'bg-ochre-50 text-ochre-600'
                        : 'bg-ivory-100 text-slateink-600'
                    }`}
                  >
                    {a.priority}
                  </span>
                  <span className="text-xs font-semibold text-slateink-900">{a.title}</span>
                  <span className="text-[11px] text-slateink-400">
                    {new Date(a.created_at).toLocaleString()}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slateink-600">{a.message}</p>
              </div>
              {!a.is_read && (
                <button
                  type="button"
                  onClick={() => markRead(a.id)}
                  className="shrink-0 rounded-md border border-ivory-300 px-3 py-1.5 text-xs font-medium text-slateink-700 hover:bg-ivory-100"
                >
                  Mark Read
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
