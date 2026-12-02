import React, { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, LoadingState, PageHeader, SortableTable } from '../components/UI'

export default function SeasonalDemandPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .get('/analytics/seasonal-demand')
      .then((res) => setData(res.data))
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <LoadingState message="Loading historical & operational seasonal demand..." />

  const hist = data?.historical_dataset || {}
  const monthly = hist.monthly_seasonality || []
  const cityByMonth = monthly.filter((m) => m.hotel === 'City Hotel')
  const resortByMonth = monthly.filter((m) => m.hotel === 'Resort Hotel')
  const mergedMonths = cityByMonth.map((c) => {
    const r = resortByMonth.find((x) => x.arrival_date_month === c.arrival_date_month)
    return {
      month: c.arrival_date_month.slice(0, 3),
      city_bookings: c.total_bookings,
      resort_bookings: r?.total_bookings || 0,
      city_cancel_pct: Number((c.cancellation_rate * 100).toFixed(1)),
      resort_cancel_pct: Number(((r?.cancellation_rate || 0) * 100).toFixed(1)),
    }
  })

  const segCols = [
    { key: 'market_segment', label: 'Market Segment', sortable: true },
    { key: 'total_bookings', label: 'Historical Bookings', type: 'number', sortable: true },
    { key: 'cancellation_rate', label: 'Cancel Rate', type: 'number', sortable: true, render: (r) => `${(r.cancellation_rate * 100).toFixed(1)}%` },
    { key: 'avg_adr', label: 'Avg ADR', type: 'number', sortable: true, render: (r) => `€${r.avg_adr.toFixed(2)}` },
    { key: 'avg_lead_time', label: 'Avg Lead (d)', type: 'number', sortable: true },
  ]

  return (
    <div>
      <PageHeader
        title="Seasonal Demand Analysis"
        description="Historical booking patterns from hotel_bookings.csv (2015–2017) alongside live operational activity."
      />
      <ErrorBanner error={error} />

      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <section className="rounded-lg border border-ivory-200 bg-white p-5">
            <h2 className="mb-3 text-sm font-semibold">Monthly Booking Volume by Property Type</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={mergedMonths}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#EAE6DD" />
                  <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line type="monotone" dataKey="city_bookings" name="City Hotel Bookings" stroke="#2F5E4E" strokeWidth={2} />
                  <Line type="monotone" dataKey="resort_bookings" name="Resort Hotel Bookings" stroke="#3B6E8C" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="rounded-lg border border-ivory-200 bg-white p-5">
            <h2 className="mb-3 text-sm font-semibold">Cancellation Rate by Lead Time Bucket</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={(hist.lead_time_buckets || []).map((b) => ({ ...b, cancel_pct: Number((b.cancellation_rate * 100).toFixed(1)) }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#EAE6DD" />
                  <XAxis dataKey="lead_time_bucket" tick={{ fontSize: 11 }} />
                  <YAxis unit="%" tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="cancel_pct" name="Cancellation Rate (%)" fill="#B7791F" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
        </div>

        <SortableTable
          caption="Historical market segment demand and cancellation summary"
          columns={segCols}
          rows={hist.market_segment_summary || []}
          rowKey={(r) => r.market_segment}
        />
      </div>
    </div>
  )
}
