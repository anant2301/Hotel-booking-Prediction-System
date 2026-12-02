import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, CheckCircle2, LogIn, LogOut, UserX, XCircle } from 'lucide-react'
import api, { getApiErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { ErrorBanner, LoadingState, PageHeader, RiskBadge, StatusBadge } from '../components/UI'

export default function BookingDetailPage() {
  const { id } = useParams()
  const { hasRole } = useAuth()
  const canOperate = hasRole('super_admin', 'hotel_manager', 'hotel_staff')

  const [booking, setBooking] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const loadBooking = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await api.get(`/bookings/${id}`)
      setBooking(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadBooking()
  }, [id])

  const runAction = async (action, label) => {
    setBusy(true)
    setError('')
    try {
      const res = await api.post(`/bookings/${id}/${action}`, { reason: label })
      setBooking(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <LoadingState message="Loading booking details..." />
  if (!booking) return <ErrorBanner error={error || 'Booking not found.'} />

  return (
    <div>
      <div className="mb-3">
        <Link to="/bookings" className="inline-flex items-center gap-1 text-xs font-medium text-slateink-500 hover:text-slateink-900">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to Bookings
        </Link>
      </div>

      <PageHeader
        title={`Booking ${booking.booking_reference}`}
        description={`${booking.hotel_name} · Guest: ${booking.guest_name} (${booking.guest_email})`}
        badge={<StatusBadge status={booking.status} />}
        actions={
          canOperate && (
            <div className="flex flex-wrap gap-2">
              {booking.status === 'pending' && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => runAction('confirm', 'Confirmed via operations desk')}
                  className="inline-flex items-center gap-1.5 rounded-md bg-sage-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sage-700"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Confirm
                </button>
              )}
              {booking.status === 'confirmed' && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => runAction('check-in', 'Guest checked in')}
                  className="inline-flex items-center gap-1.5 rounded-md bg-sage-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sage-700"
                >
                  <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
                  Check In
                </button>
              )}
              {booking.status === 'checked_in' && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => runAction('check-out', 'Guest checked out')}
                  className="inline-flex items-center gap-1.5 rounded-md bg-steel-600 px-3 py-1.5 text-xs font-medium text-white"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  Check Out
                </button>
              )}
              {(booking.status === 'pending' || booking.status === 'confirmed') && (
                <>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => runAction('cancel', 'Cancelled by operator')}
                    className="inline-flex items-center gap-1.5 rounded-md border border-red-200 bg-crimson-50 px-3 py-1.5 text-xs font-medium text-crimson-600 hover:bg-red-100"
                  >
                    <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    Cancel Booking
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => runAction('no-show', 'Marked No-Show')}
                    className="inline-flex items-center gap-1.5 rounded-md border border-amber-200 bg-ochre-50 px-3 py-1.5 text-xs font-medium text-ochre-600 hover:bg-amber-100"
                  >
                    <UserX className="h-3.5 w-3.5" aria-hidden="true" />
                    Mark No-Show
                  </button>
                </>
              )}
            </div>
          )
        }
      />

      <ErrorBanner error={error} />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <section className="rounded-lg border border-ivory-200 bg-white p-5">
            <h2 className="mb-3 text-sm font-semibold text-slateink-900">Reservation Summary</h2>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-xs sm:grid-cols-3">
              <div>
                <dt className="text-slateink-500">Arrival Date</dt>
                <dd className="mt-0.5 font-medium tabular-nums">{booking.arrival_date}</dd>
              </div>
              <div>
                <dt className="text-slateink-500">Departure Date</dt>
                <dd className="mt-0.5 font-medium tabular-nums">{booking.departure_date}</dd>
              </div>
              <div>
                <dt className="text-slateink-500">Lead Time</dt>
                <dd className="mt-0.5 font-medium tabular-nums">{booking.lead_time} days</dd>
              </div>
              <div>
                <dt className="text-slateink-500">Room Assignment</dt>
                <dd className="mt-0.5 font-medium">
                  {booking.room_number ? `#${booking.room_number}` : 'Unassigned'} (Type {booking.reserved_room_type})
                </dd>
              </div>
              <div>
                <dt className="text-slateink-500">Party Size</dt>
                <dd className="mt-0.5 font-medium">
                  {booking.adults} adults · {booking.children} children · {booking.babies} babies
                </dd>
              </div>
              <div>
                <dt className="text-slateink-500">ADR / Est. Total</dt>
                <dd className="mt-0.5 font-medium tabular-nums">
                  €{booking.adr.toFixed(2)} · €{booking.estimated_total_revenue.toFixed(2)}
                </dd>
              </div>
              <div>
                <dt className="text-slateink-500">Market Segment</dt>
                <dd className="mt-0.5 font-medium">{booking.market_segment}</dd>
              </div>
              <div>
                <dt className="text-slateink-500">Deposit Policy</dt>
                <dd className="mt-0.5 font-medium">{booking.deposit_type}</dd>
              </div>
              <div>
                <dt className="text-slateink-500">Special Requests / Parking</dt>
                <dd className="mt-0.5 font-medium">
                  {booking.total_of_special_requests} requests · {booking.required_car_parking_spaces} parking
                </dd>
              </div>
            </dl>
          </section>

          <section className="rounded-lg border border-ivory-200 bg-white p-5">
            <h2 className="mb-3 text-sm font-semibold text-slateink-900">Lifecycle Audit History</h2>
            <ul className="divide-y divide-ivory-200 text-xs">
              {(booking.status_history || []).map((h) => (
                <li key={h.id} className="flex items-center justify-between py-2.5">
                  <div>
                    <span className="font-medium text-slateink-900">
                      {h.from_status ? `${h.from_status} → ${h.to_status}` : `Created as ${h.to_status}`}
                    </span>
                    {h.reason && <span className="ml-2 text-slateink-500">({h.reason})</span>}
                  </div>
                  <time className="tabular-nums text-slateink-500">
                    {new Date(h.changed_at).toLocaleString()}
                  </time>
                </li>
              ))}
            </ul>
          </section>
        </div>

        <aside className="space-y-6">
          <section className="rounded-lg border border-ivory-200 bg-white p-5">
            <h2 className="mb-3 text-sm font-semibold text-slateink-900">ML Risk Assessment</h2>
            <div className="space-y-4">
              <div>
                <div className="text-xs text-slateink-500">Cancellation Risk (Random Forest)</div>
                <div className="mt-1.5">
                  <RiskBadge level={booking.risk_level} probability={booking.cancellation_probability} />
                </div>
              </div>
              <div>
                <div className="text-xs text-slateink-500">No-Show Indicator (Rule-Based)</div>
                <div className="mt-1.5">
                  <RiskBadge level={booking.noshow_risk_level} probability={booking.noshow_probability} />
                </div>
              </div>
              <div className="border-t border-ivory-200 pt-3">
                <Link
                  to="/cancellation-prevention"
                  className="text-xs font-medium text-sage-700 hover:underline"
                >
                  View Cancellation Prevention Queue →
                </Link>
              </div>
            </div>
          </section>
        </aside>
      </div>
    </div>
  )
}
