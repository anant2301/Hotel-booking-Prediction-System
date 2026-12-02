import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api, { getApiErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { ErrorBanner, LoadingState, PageHeader, RiskBadge, StatusBadge } from '../components/UI'

export default function CancellationPreventionPage() {
  const { hasRole } = useAuth()
  const canAction = hasRole('super_admin', 'hotel_manager', 'hotel_staff')

  const [recs, setRecs] = useState([])
  const [statusFilter, setStatusFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadRecs = async () => {
    setLoading(true)
    setError('')
    try {
      const params = statusFilter ? { status: statusFilter } : {}
      const res = await api.get('/analytics/prevention', { params })
      setRecs(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadRecs()
  }, [statusFilter])

  const updateStatus = async (id, status) => {
    try {
      await api.patch(`/analytics/prevention/${id}`, { status })
      await loadRecs()
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  return (
    <div>
      <PageHeader
        title="Cancellation Prevention"
        description="Explainable operational recommendations for medium and high-risk reservations. No automated charges or guest outreach occur without human authorization."
        actions={
          <select aria-label="Filter status" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-md border border-ivory-300 bg-white px-2.5 py-1.5 text-xs">
            <option value="">All Recommendations</option>
            <option value="pending">Pending Review</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="applied">Applied</option>
            <option value="dismissed">Dismissed</option>
          </select>
        }
      />
      <ErrorBanner error={error} onRetry={loadRecs} />

      {loading ? (
        <LoadingState />
      ) : recs.length === 0 ? (
        <div className="rounded-lg border border-ivory-200 bg-white p-8 text-center text-xs text-slateink-500">
          No prevention recommendations match the current filter.
        </div>
      ) : (
        <div className="space-y-3">
          {recs.map((r) => (
            <div key={r.id} className="flex flex-col justify-between gap-4 rounded-lg border border-ivory-200 bg-white p-4 sm:flex-row sm:items-center">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Link to={`/bookings/${r.booking_id}`} className="text-sm font-semibold text-sage-700 hover:underline">
                    {r.booking_reference}
                  </Link>
                  <span className="text-xs text-slateink-500">· {r.guest_name} · Arrival {r.arrival_date}</span>
                  <RiskBadge level={r.risk_score >= 0.65 ? 'high' : 'medium'} probability={r.risk_score} />
                  <StatusBadge status={r.status} />
                </div>
                <div className="text-sm font-medium text-slateink-900">{r.title}</div>
                <p className="text-xs text-slateink-600">{r.rationale}</p>
              </div>
              {canAction && r.status === 'pending' && (
                <div className="flex shrink-0 flex-wrap gap-2">
                  <button type="button" onClick={() => updateStatus(r.id, 'acknowledged')} className="rounded-md border border-ivory-300 px-3 py-1.5 text-xs font-medium hover:bg-ivory-100">
                    Acknowledge
                  </button>
                  <button type="button" onClick={() => updateStatus(r.id, 'applied')} className="rounded-md bg-sage-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sage-700">
                    Mark Applied
                  </button>
                  <button type="button" onClick={() => updateStatus(r.id, 'dismissed')} className="rounded-md border border-ivory-300 px-3 py-1.5 text-xs text-slateink-500 hover:bg-ivory-100">
                    Dismiss
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
