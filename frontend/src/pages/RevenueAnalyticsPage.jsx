import React, { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, KpiMetric, LoadingState, PageHeader } from '../components/UI'

export default function RevenueAnalyticsPage() {
  const [data, setData] = useState(null)
  const [hotels, setHotels] = useState([])
  const [hotelId, setHotelId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    setLoading(true)
    const params = hotelId ? { hotel_id: hotelId } : {}
    Promise.all([api.get('/analytics/revenue', { params }), api.get('/hotels')])
      .then(([revRes, hRes]) => {
        setData(revRes.data)
        setHotels(hRes.data)
      })
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [hotelId])

  const s = data?.summary || {}

  return (
    <div>
      <PageHeader
        title="Revenue Analytics & Forecasting"
        description="Estimated room revenue, ML risk-adjusted revenue forecast, and ADR trends."
        actions={
          <select aria-label="Hotel filter" value={hotelId} onChange={(e) => setHotelId(e.target.value)} className="rounded-md border border-ivory-300 bg-white px-2.5 py-1.5 text-xs">
            <option value="">All Properties</option>
            {hotels.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
          </select>
        }
      />
      <ErrorBanner error={error} />

      {loading ? (
        <LoadingState />
      ) : (
        <div className="space-y-6">
          <div className="rounded-lg border border-amber-200 bg-ochre-50 px-4 py-2.5 text-xs text-ochre-600">
            {data?.disclaimer}
          </div>

          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <KpiMetric label="Historical Est. Revenue" value={`€${Number(s.historical_estimated_revenue || 0).toLocaleString()}`} tone="sage" />
            <KpiMetric label="Gross Pipeline" value={`€${Number(s.gross_upcoming_pipeline || 0).toLocaleString()}`} />
            <KpiMetric label="Expected Forecast" value={`€${Number(s.expected_forecast_revenue || 0).toLocaleString()}`} tone="steel" />
            <KpiMetric label="Revenue at Risk" value={`€${Number(s.estimated_revenue_at_risk || 0).toLocaleString()}`} tone="crimson" />
            <KpiMetric label="Average ADR" value={`€${Number(s.average_adr || 0).toFixed(2)}`} />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="rounded-lg border border-ivory-200 bg-white p-5">
              <h2 className="mb-3 text-sm font-semibold">Estimated vs Risk-Adjusted Forecast Revenue</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data?.monthly_trends || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#EAE6DD" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="historical_estimated" name="Historical Est. (€)" fill="#2F5E4E" />
                    <Bar dataKey="expected_forecast" name="Expected Forecast (€)" fill="#3B6E8C" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>

            <section className="rounded-lg border border-ivory-200 bg-white p-5">
              <h2 className="mb-3 text-sm font-semibold">Historical Dataset ADR Seasonality (hotel_bookings.csv)</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data?.historical_dataset_adr_by_month?.filter((r) => r.hotel === 'City Hotel') || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#EAE6DD" />
                    <XAxis dataKey="arrival_date_month" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="avg_adr" name="City Hotel Avg ADR (€)" stroke="#2F5E4E" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>
        </div>
      )}
    </div>
  )
}
