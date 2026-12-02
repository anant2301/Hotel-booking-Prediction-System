import React, { useEffect, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, KpiMetric, LoadingState, PageHeader, SortableTable } from '../components/UI'

export default function OccupancyForecastPage() {
  const [data, setData] = useState(null)
  const [hotels, setHotels] = useState([])
  const [hotelId, setHotelId] = useState('')
  const [horizon, setHorizon] = useState(30)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    setLoading(true)
    const params = { horizon_days: horizon }
    if (hotelId) params.hotel_id = hotelId
    Promise.all([api.get('/analytics/occupancy', { params }), api.get('/hotels')])
      .then(([occRes, hRes]) => {
        setData(occRes.data)
        setHotels(hRes.data)
      })
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [hotelId, horizon])

  const hotelCols = [
    { key: 'hotel_name', label: 'Property', sortable: true },
    { key: 'capacity', label: 'Operational Rooms', type: 'number', sortable: true },
    { key: 'current_occupancy_pct', label: 'Actual Occupancy Today', type: 'number', sortable: true, render: (r) => `${r.current_occupancy_pct}%` },
    { key: 'expected_7d_avg_occupancy_pct', label: 'Expected 7-Day Avg (Risk-Adj)', type: 'number', sortable: true, render: (r) => `${r.expected_7d_avg_occupancy_pct}%` },
  ]

  return (
    <div>
      <PageHeader
        title="Occupancy Forecasting"
        description="Actual room occupancy contrasted with ML risk-adjusted expected occupancy over your forecast horizon."
        actions={
          <div className="flex gap-2">
            <select aria-label="Property filter" value={hotelId} onChange={(e) => setHotelId(e.target.value)} className="rounded-md border border-ivory-300 bg-white px-2.5 py-1.5 text-xs">
              <option value="">All Properties</option>
              {hotels.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
            </select>
            <select aria-label="Forecast horizon" value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} className="rounded-md border border-ivory-300 bg-white px-2.5 py-1.5 text-xs">
              <option value={14}>14-Day Horizon</option>
              <option value={30}>30-Day Horizon</option>
              <option value={60}>60-Day Horizon</option>
            </select>
          </div>
        }
      />
      <ErrorBanner error={error} />
      {loading ? (
        <LoadingState />
      ) : (
        <div className="space-y-6">
          <div className="rounded-lg border border-ivory-200 bg-steel-50 px-4 py-3 text-xs text-steel-600">
            {data?.methodology_note}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <KpiMetric label="Actual Today Occupancy" value={`${data?.current_occupancy_pct ?? 0}%`} tone="sage" />
            <KpiMetric label={`Expected Avg (${horizon}d Forecast)`} value={`${data?.expected_occupancy_next_period_pct ?? 0}%`} tone="steel" />
            <KpiMetric label="Operational Room Capacity" value={data?.operational_capacity ?? 0} />
          </div>

          <section className="rounded-lg border border-ivory-200 bg-white p-5">
            <h2 className="mb-3 text-sm font-semibold">Actual vs Booked vs Expected (Risk-Adjusted) Occupancy</h2>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data?.daily_trend || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#EAE6DD" />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                  <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line type="monotone" dataKey="actual_occupancy_pct" name="Actual Occupancy (%)" stroke="#2F5E4E" strokeWidth={2.5} connectNulls={false} />
                  <Line type="monotone" dataKey="booked_on_books_pct" name="On-the-Books (%)" stroke="#94A3B8" strokeDasharray="4 4" dot={false} />
                  <Line type="monotone" dataKey="expected_occupancy_pct" name="Expected Risk-Adjusted (%)" stroke="#3B6E8C" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>

          <SortableTable caption="Hotel-wise occupancy comparison" columns={hotelCols} rows={data?.hotel_wise || []} rowKey={(r) => r.hotel_id} />
        </div>
      )}
    </div>
  )
}
