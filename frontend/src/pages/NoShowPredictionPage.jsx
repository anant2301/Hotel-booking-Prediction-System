import React, { useEffect, useState } from 'react'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, PageHeader, RiskBadge } from '../components/UI'

export default function NoShowPredictionPage() {
  const [meta, setMeta] = useState(null)
  const [form, setForm] = useState({
    hotel: 'City Hotel',
    lead_time: 140,
    arrival_date_month: 'August',
    stays_in_weekend_nights: 1,
    stays_in_week_nights: 2,
    adults: 2,
    children: 0,
    babies: 0,
    deposit_type: 'No Deposit',
    market_segment: 'Online TA',
    customer_type: 'Transient',
    previous_cancellations: 1,
    total_of_special_requests: 0,
    required_car_parking_spaces: 0,
    booking_changes: 0,
    adr: 120,
  })
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    api.get('/models/evaluation').then((res) => setMeta(res.data?.metadata?.noshow_model)).catch(() => {})
  }, [])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const res = await api.post('/predictions/noshow', {
        ...form,
        lead_time: Number(form.lead_time),
        previous_cancellations: Number(form.previous_cancellations),
        total_of_special_requests: Number(form.total_of_special_requests),
        required_car_parking_spaces: Number(form.required_car_parking_spaces),
        booking_changes: Number(form.booking_changes),
        adr: Number(form.adr),
      })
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
        title="No-Show Risk Indicator"
        description="Dedicated pre-arrival no-show triage separated from cancellation prediction, with transparent class-imbalance metrics."
      />
      <ErrorBanner error={error} />

      <div className="mb-6 rounded-lg border border-amber-200 bg-ochre-50 p-4 text-xs text-slateink-800">
        <div className="font-semibold text-ochre-600">Transparency Notice: Rule-Based Indicator (Not an ML Classifier)</div>
        <p className="mt-1">
          In <code>hotel_bookings.csv</code>, No-Show represents only <strong>1.01%</strong> (1,207 of 119,390) of records.
          We evaluated balanced Logistic Regression, Random Forest, and HistGradientBoosting on chronological holdout data;
          while ROC-AUC reached {meta?.all_candidates?.[0]?.holdout_metrics?.roc_auc ?? 0.75}, Precision remained{' '}
          {meta?.holdout_metrics?.precision ?? 0.036} (F1: {meta?.holdout_metrics?.f1_score ?? 0.056}).
          Per strict ML integrity standards, StaySense AI uses an explicit, explainable rule-based indicator rather than claiming a high-precision ML no-show classifier.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form onSubmit={handleSubmit} className="rounded-lg border border-ivory-200 bg-white p-5 lg:col-span-6">
          <h2 className="mb-4 text-sm font-semibold">Pre-Arrival Booking Signals</h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="ns-dep" className="block text-xs font-medium text-slateink-700">Deposit Type</label>
              <select id="ns-dep" value={form.deposit_type} onChange={(e) => setForm({ ...form, deposit_type: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
                <option value="No Deposit">No Deposit</option>
                <option value="Non Refund">Non Refund</option>
                <option value="Refundable">Refundable</option>
              </select>
            </div>
            <div>
              <label htmlFor="ns-lead" className="block text-xs font-medium text-slateink-700">Lead Time (Days)</label>
              <input id="ns-lead" type="number" min={0} value={form.lead_time} onChange={(e) => setForm({ ...form, lead_time: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="ns-prevc" className="block text-xs font-medium text-slateink-700">Prior Cancellations</label>
              <input id="ns-prevc" type="number" min={0} value={form.previous_cancellations} onChange={(e) => setForm({ ...form, previous_cancellations: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="ns-req" className="block text-xs font-medium text-slateink-700">Special Requests</label>
              <input id="ns-req" type="number" min={0} value={form.total_of_special_requests} onChange={(e) => setForm({ ...form, total_of_special_requests: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="ns-park" className="block text-xs font-medium text-slateink-700">Parking Spaces</label>
              <input id="ns-park" type="number" min={0} value={form.required_car_parking_spaces} onChange={(e) => setForm({ ...form, required_car_parking_spaces: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
            </div>
            <div>
              <label htmlFor="ns-seg" className="block text-xs font-medium text-slateink-700">Market Segment</label>
              <select id="ns-seg" value={form.market_segment} onChange={(e) => setForm({ ...form, market_segment: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
                <option value="Online TA">Online TA</option>
                <option value="Direct">Direct</option>
                <option value="Corporate">Corporate</option>
                <option value="Offline TA/TO">Offline TA/TO</option>
              </select>
            </div>
          </div>
          <div className="mt-5 flex justify-end border-t border-ivory-200 pt-4">
            <button type="submit" disabled={loading} className="rounded-md bg-sage-600 px-4 py-2 text-xs font-medium text-white hover:bg-sage-700">
              {loading ? 'Evaluating...' : 'Evaluate No-Show Risk'}
            </button>
          </div>
        </form>

        <section className="rounded-lg border border-ivory-200 bg-white p-5 lg:col-span-6">
          <h2 className="mb-3 text-sm font-semibold">No-Show Triage &amp; Benchmark Experiments</h2>
          {result && (
            <div className="mb-5 space-y-3 rounded-lg border border-ivory-200 bg-ivory-50 p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slateink-600">{result.predicted_outcome}</span>
                <RiskBadge level={result.risk_level} probability={result.noshow_probability} />
              </div>
              <p className="text-xs text-slateink-800">{result.recommended_action}</p>
              <ul className="space-y-1 text-xs">
                {result.explanation?.top_factors?.map((f) => (
                  <li key={f.feature} className="flex justify-between">
                    <span>{f.label}</span>
                    <span className={f.contribution > 0 ? 'text-crimson-600 font-medium' : 'text-sage-700 font-medium'}>
                      {f.contribution > 0 ? '+' : ''}{(f.contribution * 100).toFixed(0)} pts
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {meta?.all_candidates && (
            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slateink-500">
                Evaluated No-Show ML Experiments (Chronological Holdout)
              </h3>
              <table className="min-w-full text-left text-xs">
                <thead className="border-b border-ivory-200 text-slateink-500">
                  <tr>
                    <th className="py-1.5 pr-2">Model</th>
                    <th className="py-1.5 pr-2">ROC-AUC</th>
                    <th className="py-1.5 pr-2">PR-AUC</th>
                    <th className="py-1.5 pr-2">Precision</th>
                    <th className="py-1.5 pr-2">Recall</th>
                    <th className="py-1.5">F1</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ivory-200">
                  {meta.all_candidates.map((c) => (
                    <tr key={c.algorithm}>
                      <td className="py-1.5 pr-2 font-medium">{c.algorithm}</td>
                      <td className="py-1.5 pr-2 tabular-nums">{c.holdout_metrics.roc_auc}</td>
                      <td className="py-1.5 pr-2 tabular-nums">{c.holdout_metrics.pr_auc}</td>
                      <td className="py-1.5 pr-2 tabular-nums">{c.holdout_metrics.precision}</td>
                      <td className="py-1.5 pr-2 tabular-nums">{c.holdout_metrics.recall}</td>
                      <td className="py-1.5 tabular-nums">{c.holdout_metrics.f1_score}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
