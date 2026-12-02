import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, KpiMetric, LoadingState, PageHeader, RiskBadge, SortableTable } from '../components/UI'

export default function RiskAnalysisPage() {
  const [data, setData] = useState(null)
  const [hotels, setHotels] = useState([])
  const [filters, setFilters] = useState({ hotel_id: '', risk_level: '', arrival_from: '', arrival_to: '' })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadRisk = async () => {
    setLoading(true)
    setError('')
    try {
      const params = {}
      if (filters.hotel_id) params.hotel_id = filters.hotel_id
      if (filters.risk_level) params.risk_level = filters.risk_level
      if (filters.arrival_from) params.arrival_from = filters.arrival_from
      if (filters.arrival_to) params.arrival_to = filters.arrival_to
      const [rRes, hRes] = await Promise.all([api.get('/analytics/risk-analysis', { params }), api.get('/hotels')])
      setData(rRes.data)
      setHotels(hRes.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadRisk()
  }, [filters.hotel_id, filters.risk_level, filters.arrival_from, filters.arrival_to])

  const dist = data?.risk_distribution || { low: 0, medium: 0, high: 0 }
  const pieData = [
    { name: 'Low Risk', value: dist.low, color: '#2F5E4E' },
    { name: 'Medium Risk', value: dist.medium, color: '#B7791F' },
    { name: 'High Risk', value: dist.high, color: '#B83B3B' },
  ]

  const columns = [
    {
      key: 'booking_reference',
      label: 'Reference',
      sortable: true,
      render: (b) => <Link to={`/bookings/${b.id}`} className="font-semibold text-sage-700 hover:underline">{b.booking_reference}</Link>,
    },
    { key: 'hotel_name', label: 'Hotel', sortable: true },
    { key: 'guest_name', label: 'Guest', sortable: true },
    { key: 'arrival_date', label: 'Arrival', sortable: true },
    { key: 'cancellation_probability', label: 'Probability', type: 'number', sortable: true, render: (b) => <RiskBadge level={b.risk_level} probability={b.cancellation_probability} /> },
    { key: 'risk_factors', label: 'Key Risk Drivers', render: (b) => <span className="text-xs text-slateink-600">{b.risk_factors.join(', ') || 'Baseline'}</span> },
  ]

  return (
    <div>
      <PageHeader
        title="Booking Risk Analysis"
        description="Portfolio risk distribution across Low, Medium, and High risk reservations by property and arrival window."
      />
      <ErrorBanner error={error} onRetry={loadRisk} />

      <div className="mb-4 grid grid-cols-1 gap-3 rounded-lg border border-ivory-200 bg-white p-4 sm:grid-cols-4">
        <div>
          <label htmlFor="ra-h" className="block text-xs font-medium text-slateink-700">Hotel</label>
          <select id="ra-h" value={filters.hotel_id} onChange={(e) => setFilters({ ...filters, hotel_id: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
            <option value="">All Hotels</option>
            {hotels.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="ra-r" className="block text-xs font-medium text-slateink-700">Risk Tier</label>
          <select id="ra-r" value={filters.risk_level} onChange={(e) => setFilters({ ...filters, risk_level: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
            <option value="">All Tiers</option>
            <option value="high">High Risk</option>
            <option value="medium">Medium Risk</option>
            <option value="low">Low Risk</option>
          </select>
        </div>
        <div>
          <label htmlFor="ra-af" className="block text-xs font-medium text-slateink-700">Arrival From</label>
          <input id="ra-af" type="date" value={filters.arrival_from} onChange={(e) => setFilters({ ...filters, arrival_from: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
        </div>
        <div>
          <label htmlFor="ra-at" className="block text-xs font-medium text-slateink-700">Arrival To</label>
          <input id="ra-at" type="date" value={filters.arrival_to} onChange={(e) => setFilters({ ...filters, arrival_to: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
        </div>
      </div>

      {loading ? (
        <LoadingState />
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <KpiMetric label="Active Analyzed" value={data?.total_analyzed || 0} />
            <KpiMetric label="Low Risk" value={dist.low} tone="sage" />
            <KpiMetric label="Medium Risk" value={dist.medium} tone="amber" />
            <KpiMetric label="High Risk" value={dist.high} tone="crimson" />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="rounded-lg border border-ivory-200 bg-white p-5">
              <h2 className="mb-3 text-sm font-semibold">Risk Tier Distribution</h2>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={pieData} dataKey="value" nameKey="name" innerRadius={50} outerRadius={80} paddingAngle={3}>
                      {pieData.map((entry) => <Cell key={entry.name} fill={entry.color} />)}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </section>
            <section className="rounded-lg border border-ivory-200 bg-white p-5">
              <h2 className="mb-3 text-sm font-semibold">Hotel-Wise Risk Comparison</h2>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data?.hotel_comparison || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#EAE6DD" />
                    <XAxis dataKey="hotel_name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="low" stackId="a" fill="#2F5E4E" name="Low" />
                    <Bar dataKey="medium" stackId="a" fill="#B7791F" name="Medium" />
                    <Bar dataKey="high" stackId="a" fill="#B83B3B" name="High" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>

          <SortableTable caption="Analyzed booking risk table" columns={columns} rows={data?.bookings || []} rowKey={(b) => b.id} />
        </div>
      )}
    </div>
  )
}
