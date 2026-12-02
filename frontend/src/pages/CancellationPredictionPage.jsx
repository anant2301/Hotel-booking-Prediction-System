import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, PageHeader, RiskBadge } from '../components/UI'

const INITIAL_FORM = {
  hotel: 'City Hotel',
  lead_time: 120,
  arrival_date_month: 'August',
  arrival_date_week_number: 33,
  arrival_date_day_of_month: 15,
  stays_in_weekend_nights: 1,
  stays_in_week_nights: 3,
  adults: 2,
  children: 0,
  babies: 0,
  meal: 'BB',
  country: 'PRT',
  market_segment: 'Online TA',
  distribution_channel: 'TA/TO',
  is_repeated_guest: 0,
  previous_cancellations: 0,
  previous_bookings_not_canceled: 0,
  reserved_room_type: 'A',
  deposit_type: 'No Deposit',
  customer_type: 'Transient',
  adr: 135,
  required_car_parking_spaces: 0,
  total_of_special_requests: 0,
  booking_changes: 0,
  days_in_waiting_list: 0,
}

export default function CancellationPredictionPage() {
  const [form, setForm] = useState(INITIAL_FORM)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const setField = (k, v) => setForm((prev) => ({ ...prev, [k]: v }))

  const handlePredict = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const payload = {
        ...form,
        lead_time: Number(form.lead_time),
        arrival_date_week_number: Number(form.arrival_date_week_number),
        arrival_date_day_of_month: Number(form.arrival_date_day_of_month),
        stays_in_weekend_nights: Number(form.stays_in_weekend_nights),
        stays_in_week_nights: Number(form.stays_in_week_nights),
        adults: Number(form.adults),
        children: Number(form.children),
        babies: Number(form.babies),
        is_repeated_guest: Number(form.is_repeated_guest),
        previous_cancellations: Number(form.previous_cancellations),
        previous_bookings_not_canceled: Number(form.previous_bookings_not_canceled),
        adr: Number(form.adr),
        required_car_parking_spaces: Number(form.required_car_parking_spaces),
        total_of_special_requests: Number(form.total_of_special_requests),
        booking_changes: Number(form.booking_changes),
        days_in_waiting_list: Number(form.days_in_waiting_list),
      }
      const res = await api.post('/predictions/cancellation', payload)
      setResult(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Booking Cancellation Prediction"
        description="Score a reservation using booking-time features and inspect real SHAP feature attributions."
      />
      <ErrorBanner error={error} />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form onSubmit={handlePredict} className="rounded-lg border border-ivory-200 bg-white p-5 lg:col-span-7">
          <h2 className="mb-4 text-sm font-semibold text-slateink-900">Booking Parameters</h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label htmlFor="p-hotel" className="block text-xs font-medium text-slateink-700">Hotel Category</label>
              <select id="p-hotel" value={form.hotel} onChange={(e) => setField('hotel', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
                <option value="City Hotel">City Hotel</option>
                <option value="Resort Hotel">Resort Hotel</option>
              </select>
            </div>
            <div>
              <label htmlFor="p-lead" className="block text-xs font-medium text-slateink-700">Lead Time (Days)</label>
              <input id="p-lead" type="number" min={0} value={form.lead_time} onChange={(e) => setField('lead_time', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="p-month" className="block text-xs font-medium text-slateink-700">Arrival Month</label>
              <select id="p-month" value={form.arrival_date_month} onChange={(e) => setField('arrival_date_month', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
                {['January','February','March','April','May','June','July','August','September','October','November','December'].map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="p-wknd" className="block text-xs font-medium text-slateink-700">Weekend Nights</label>
              <input id="p-wknd" type="number" min={0} value={form.stays_in_weekend_nights} onChange={(e) => setField('stays_in_weekend_nights', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="p-wk" className="block text-xs font-medium text-slateink-700">Week Nights</label>
              <input id="p-wk" type="number" min={0} value={form.stays_in_week_nights} onChange={(e) => setField('stays_in_week_nights', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="p-adr" className="block text-xs font-medium text-slateink-700">ADR (€)</label>
              <input id="p-adr" type="number" min={0} step="0.5" value={form.adr} onChange={(e) => setField('adr', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="p-adults" className="block text-xs font-medium text-slateink-700">Adults</label>
              <input id="p-adults" type="number" min={0} value={form.adults} onChange={(e) => setField('adults', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="p-children" className="block text-xs font-medium text-slateink-700">Children</label>
              <input id="p-children" type="number" min={0} value={form.children} onChange={(e) => setField('children', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="p-country" className="block text-xs font-medium text-slateink-700">Country Code</label>
              <input id="p-country" value={form.country} onChange={(e) => setField('country', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="p-seg" className="block text-xs font-medium text-slateink-700">Market Segment</label>
              <select id="p-seg" value={form.market_segment} onChange={(e) => setField('market_segment', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
                {['Online TA', 'Offline TA/TO', 'Direct', 'Corporate', 'Groups', 'Complementary'].map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="p-chan" className="block text-xs font-medium text-slateink-700">Distribution Channel</label>
              <select id="p-chan" value={form.distribution_channel} onChange={(e) => setField('distribution_channel', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
                {['TA/TO', 'Direct', 'Corporate', 'GDS'].map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="p-dep" className="block text-xs font-medium text-slateink-700">Deposit Type</label>
              <select id="p-dep" value={form.deposit_type} onChange={(e) => setField('deposit_type', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
                <option value="No Deposit">No Deposit</option>
                <option value="Non Refund">Non Refund</option>
                <option value="Refundable">Refundable</option>
              </select>
            </div>
            <div>
              <label htmlFor="p-cust" className="block text-xs font-medium text-slateink-700">Customer Type</label>
              <select id="p-cust" value={form.customer_type} onChange={(e) => setField('customer_type', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
                {['Transient', 'Transient-Party', 'Contract', 'Group'].map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="p-prevc" className="block text-xs font-medium text-slateink-700">Previous Cancellations</label>
              <input id="p-prevc" type="number" min={0} value={form.previous_cancellations} onChange={(e) => setField('previous_cancellations', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="p-req" className="block text-xs font-medium text-slateink-700">Special Requests</label>
              <input id="p-req" type="number" min={0} value={form.total_of_special_requests} onChange={(e) => setField('total_of_special_requests', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="p-park" className="block text-xs font-medium text-slateink-700">Car Parking Spaces</label>
              <input id="p-park" type="number" min={0} value={form.required_car_parking_spaces} onChange={(e) => setField('required_car_parking_spaces', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="p-room" className="block text-xs font-medium text-slateink-700">Reserved Room Type</label>
              <select id="p-room" value={form.reserved_room_type} onChange={(e) => setField('reserved_room_type', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
                {['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H'].map((t) => (
                  <option key={t} value={t}>Type {t}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="p-rep" className="block text-xs font-medium text-slateink-700">Repeated Guest</label>
              <select id="p-rep" value={form.is_repeated_guest} onChange={(e) => setField('is_repeated_guest', e.target.value)} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
                <option value={0}>No</option>
                <option value={1}>Yes</option>
              </select>
            </div>
          </div>

          <div className="mt-5 flex justify-end border-t border-ivory-200 pt-4">
            <button
              type="submit"
              disabled={loading}
              className="rounded-md bg-sage-600 px-4 py-2 text-xs font-medium text-white hover:bg-sage-700 disabled:opacity-60"
            >
              {loading ? 'Running Prediction...' : 'Predict Cancellation Risk'}
            </button>
          </div>
        </form>

        <section className="rounded-lg border border-ivory-200 bg-white p-5 lg:col-span-5">
          <h2 className="text-sm font-semibold text-slateink-900">Prediction Result &amp; Explainability</h2>
          {!result ? (
            <p className="mt-6 text-xs text-slateink-500">
              Submit booking details to compute cancellation probability, risk tier, recommended action, and SHAP factor contributions.
            </p>
          ) : (
            <div className="mt-4 space-y-4">
              <div className="rounded-lg border border-ivory-200 bg-ivory-50 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slateink-500">Cancellation Probability</span>
                  <RiskBadge level={result.risk_level} />
                </div>
                <div className="mt-1 text-3xl font-semibold tabular-nums text-slateink-900">
                  {result.cancellation_percentage.toFixed(1)}%
                </div>
                <div className="mt-1 text-xs font-medium text-slateink-700">
                  Outcome: {result.predicted_outcome}
                </div>
                <div className="mt-1 text-[11px] text-slateink-500">
                  Model: {result.model_algorithm} v{result.model_version} · Method: {result.explanation.method}
                </div>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slateink-500">
                  Recommended Action
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-slateink-800">{result.recommended_action}</p>
              </div>

              <div>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slateink-500">
                  Top Contributing Factors
                </h3>
                <ul className="space-y-1.5 text-xs">
                  {result.explanation.top_factors.map((f) => (
                    <li key={f.feature} className="flex items-center justify-between rounded border border-ivory-200 px-2.5 py-1.5">
                      <span className="text-slateink-800">{f.label}</span>
                      <span
                        className={`font-semibold tabular-nums ${
                          f.contribution > 0 ? 'text-crimson-600' : 'text-sage-700'
                        }`}
                      >
                        {f.contribution > 0 ? '+' : ''}
                        {(f.contribution * 100).toFixed(1)}%
                      </span>
                    </li>
                  ))}
                </ul>
              </div>

              {result.id && (
                <div className="border-t border-ivory-200 pt-3">
                  <Link to={`/explanations?id=${result.id}`} className="text-xs font-medium text-sage-700 hover:underline">
                    Open Full Explanation View →
                  </Link>
                </div>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
