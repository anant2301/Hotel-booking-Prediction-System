import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import api, { getApiErrorMessage } from '../api/client'
import {
  ErrorBanner,
  KpiMetric,
  LoadingState,
  PageHeader,
  RiskBadge,
  StatusBadge,
} from '../components/UI'

export default function DashboardPage() {
  const [data, setData] = useState(null)
  const [hotels, setHotels] = useState([])
  const [selectedHotel, setSelectedHotel] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadData = async (hotelId = selectedHotel) => {
    setLoading(true)
    setError('')
    try {
      const params = hotelId ? { hotel_id: hotelId } : {}
      const [dashRes, hotelsRes] = await Promise.all([
        api.get('/analytics/dashboard', { params }),
        api.get('/hotels'),
      ])
      setData(dashRes.data)
      setHotels(hotelsRes.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [selectedHotel])

  if (loading && !data) return <LoadingState message="Loading live operations workspace..." />

  const kpis = data?.kpis || {}

  return (
    <div>
      <PageHeader
        title="Operations Dashboard"
        description="Live hospitality performance, booking risk exposure, and upcoming arrivals."
        actions={
          <div className="flex items-center gap-2">
            <label htmlFor="dash-hotel-filter" className="sr-only">
              Filter by hotel
            </label>
            <select
              id="dash-hotel-filter"
              value={selectedHotel}
              onChange={(e) => setSelectedHotel(e.target.value)}
              className="rounded-md border border-ivory-300 bg-white px-3 py-1.5 text-xs font-medium text-slateink-700"
            >
              <option value="">All Accessible Properties</option>
              {hotels.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.name}
                </option>
              ))}
            </select>
            <Link
              to="/bookings"
              className="rounded-md border border-ivory-300 bg-white px-3 py-1.5 text-xs font-medium text-slateink-700 hover:bg-ivory-100"
            >
              Manage Bookings
            </Link>
          </div>
        }
      />

      <ErrorBanner error={error} onRetry={() => loadData()} />

      {/* Compact KPI Row */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <KpiMetric label="Total Bookings" value={kpis.total_bookings ?? 0} subtext={`${kpis.confirmed_bookings ?? 0} confirmed/active`} />
        <KpiMetric
          label="Cancellation Rate"
          value={`${kpis.cancellation_rate_pct ?? 0}%`}
          subtext={`${kpis.cancelled_bookings ?? 0} cancelled · ${kpis.noshow_bookings ?? 0} no-show`}
          tone={kpis.cancellation_rate_pct > 30 ? 'crimson' : 'neutral'}
        />
        <KpiMetric
          label="Today Occupancy"
          value={`${kpis.occupancy_rate_pct ?? 0}%`}
          subtext={`${kpis.occupied_rooms_today ?? 0} / ${kpis.operational_room_capacity ?? 0} rooms`}
          tone="sage"
        />
        <KpiMetric
          label="Est. Room Revenue"
          value={`€${Number(kpis.estimated_revenue ?? 0).toLocaleString()}`}
          subtext="Estimated (ADR × Nights)"
          tone="steel"
        />
        <KpiMetric label="Average ADR" value={`€${Number(kpis.avg_adr ?? 0).toFixed(2)}`} subtext="Across non-cancelled stays" />
        <KpiMetric
          label="High-Risk Active"
          value={kpis.high_risk_bookings ?? 0}
          subtext={`${kpis.unread_alerts ?? 0} unread alerts`}
          tone={kpis.high_risk_bookings > 0 ? 'amber' : 'sage'}
        />
      </div>

      {/* Main Analytics Grid */}
      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="rounded-lg border border-ivory-200 bg-white p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slateink-900">Operational Booking Trends</h2>
              <p className="text-xs text-slateink-500">Monthly reservations vs cancellations from live DB</p>
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data?.booking_trends || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#EAE6DD" />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748B' }} allowDecimals={false} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="total" name="Total Bookings" stroke="#2F5E4E" strokeWidth={2} />
                <Line type="monotone" dataKey="confirmed" name="Confirmed / Completed" stroke="#3B6E8C" strokeWidth={2} />
                <Line type="monotone" dataKey="cancelled" name="Cancelled" stroke="#B83B3B" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-lg border border-ivory-200 bg-white p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slateink-900">Actionable Alerts</h2>
            <Link to="/alerts" className="text-xs font-medium text-sage-700 hover:underline">
              View all
            </Link>
          </div>
          {data?.recent_alerts?.length ? (
            <ul className="divide-y divide-ivory-200">
              {data.recent_alerts.map((a) => (
                <li key={a.id} className="py-2.5 first:pt-0 last:pb-0">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-medium text-slateink-900">{a.title}</span>
                    <span
                      className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                        a.priority === 'high'
                          ? 'bg-crimson-50 text-crimson-600'
                          : a.priority === 'medium'
                          ? 'bg-ochre-50 text-ochre-600'
                          : 'bg-ivory-100 text-slateink-500'
                      }`}
                    >
                      {a.priority}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-slateink-500 line-clamp-2">{a.message}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="py-8 text-center text-xs text-slateink-500">No recent operational alerts.</p>
          )}
        </section>
      </div>

      {/* Upcoming Arrivals & Hotel Comparisons */}
      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-lg border border-ivory-200 bg-white p-5">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slateink-900">Upcoming Arrivals (Next 7 Days)</h2>
              <p className="text-xs text-slateink-500">Reservations pending check-in with ML risk indicators</p>
            </div>
            <Link to="/risk-analysis" className="text-xs font-medium text-sage-700 hover:underline">
              Risk Analysis
            </Link>
          </div>
          {data?.upcoming_arrivals?.length ? (
            <div className="overflow-x-auto">
              <table className="min-w-full text-left text-xs">
                <thead className="border-b border-ivory-200 text-slateink-500">
                  <tr>
                    <th scope="col" className="py-2 pr-3 font-semibold">Ref</th>
                    <th scope="col" className="py-2 pr-3 font-semibold">Guest</th>
                    <th scope="col" className="py-2 pr-3 font-semibold">Arrival</th>
                    <th scope="col" className="py-2 pr-3 font-semibold">Status</th>
                    <th scope="col" className="py-2 font-semibold">ML Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ivory-200">
                  {data.upcoming_arrivals.map((b) => (
                    <tr key={b.id}>
                      <td className="py-2.5 pr-3 font-medium">
                        <Link to={`/bookings/${b.id}`} className="text-sage-700 hover:underline">
                          {b.booking_reference}
                        </Link>
                      </td>
                      <td className="py-2.5 pr-3 text-slateink-900">{b.guest_name}</td>
                      <td className="py-2.5 pr-3 tabular-nums text-slateink-600">{b.arrival_date}</td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge status={b.status} />
                      </td>
                      <td className="py-2.5">
                        <RiskBadge level={b.risk_level} probability={b.cancellation_probability} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="py-8 text-center text-xs text-slateink-500">No arrivals scheduled in the next 7 days.</p>
          )}
        </section>

        <section className="rounded-lg border border-ivory-200 bg-white p-5">
          <div className="mb-3">
            <h2 className="text-sm font-semibold text-slateink-900">Property Comparison</h2>
            <p className="text-xs text-slateink-500">Estimated revenue and occupancy across accessible properties</p>
          </div>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.hotel_comparisons || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#EAE6DD" />
                <XAxis dataKey="hotel_name" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="occupancy_rate" name="Occupancy (%)" fill="#2F5E4E" radius={[4, 4, 0, 0]} />
                <Bar dataKey="cancellation_rate" name="Cancel Rate (%)" fill="#B83B3B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-3 border-t border-ivory-200 pt-2.5 text-[11px] text-slateink-500">
            Historical dataset baseline (2015–2017): {data?.historical_dataset_baseline?.total_raw_records?.toLocaleString()} records,{' '}
            {((data?.historical_dataset_baseline?.overall_cancellation_rate || 0) * 100).toFixed(1)}% historical cancellation rate.
          </p>
        </section>
      </div>
    </div>
  )
}
