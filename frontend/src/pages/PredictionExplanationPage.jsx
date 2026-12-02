import React, { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, LoadingState, PageHeader, RiskBadge } from '../components/UI'

export default function PredictionExplanationPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [history, setHistory] = useState([])
  const [selected, setSelected] = useState(null)
  const [globalImp, setGlobalImp] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const load = async () => {
      setLoading(true)
      try {
        const [histRes, evalRes] = await Promise.all([
          api.get('/predictions/history?prediction_type=cancellation&limit=30'),
          api.get('/models/evaluation'),
        ])
        setHistory(histRes.data)
        setGlobalImp(evalRes.data?.metadata?.cancellation_model?.global_feature_importance || [])
        const qId = searchParams.get('id')
        const chosen = qId ? histRes.data.find((p) => String(p.id) === qId) : histRes.data[0]
        if (chosen) setSelected(chosen)
      } catch (err) {
        setError(getApiErrorMessage(err))
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const selectPred = async (id) => {
    setSearchParams({ id: String(id) })
    try {
      const res = await api.get(`/predictions/${id}`)
      setSelected(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  if (loading) return <LoadingState message="Loading SHAP attributions and global importance..." />

  const factors = selected?.explanation?.top_factors || []

  return (
    <div>
      <PageHeader
        title="Explainable AI (SHAP Attributions)"
        description="Inspect global feature importance alongside individual booking positive and negative prediction drivers."
      />
      <ErrorBanner error={error} />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="rounded-lg border border-ivory-200 bg-white p-5 lg:col-span-5">
          <h2 className="mb-3 text-sm font-semibold">Global Feature Importance</h2>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={globalImp.slice(0, 10)} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#EAE6DD" />
                <XAxis type="number" tick={{ fontSize: 10 }} />
                <YAxis type="category" dataKey="label" width={150} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="importance" fill="#2F5E4E" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-lg border border-ivory-200 bg-white p-5 lg:col-span-7">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold">Individual Booking Attribution</h2>
              <p className="text-xs text-slateink-500">Select a scored prediction to inspect exact local SHAP values</p>
            </div>
            <label htmlFor="exp-select" className="sr-only">Select prediction</label>
            <select
              id="exp-select"
              value={selected?.id || ''}
              onChange={(e) => selectPred(e.target.value)}
              className="rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs"
            >
              {history.map((p) => (
                <option key={p.id} value={p.id}>
                  #{p.id} · {p.input_payload?.hotel || 'Booking'} · {(p.probability * 100).toFixed(1)}% ({p.risk_level})
                </option>
              ))}
            </select>
          </div>

          {selected ? (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-ivory-50 p-3 text-xs">
                <div>
                  <span className="font-semibold text-slateink-900">{selected.predicted_outcome}</span>
                  <span className="ml-2 text-slateink-500">Method: {selected.explanation?.method || 'SHAP TreeExplainer'}</span>
                </div>
                <RiskBadge level={selected.risk_level} probability={selected.probability} />
              </div>

              {factors.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={factors} layout="vertical" margin={{ left: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#EAE6DD" />
                      <XAxis type="number" tick={{ fontSize: 10 }} />
                      <YAxis type="category" dataKey="label" width={160} tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Bar dataKey="contribution" name="Contribution">
                        {factors.map((f) => (
                          <Cell key={f.feature} fill={f.contribution > 0 ? '#B83B3B' : '#2F5E4E'} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-xs text-slateink-500">Batch summary record selected. Run a single prediction for full vector attributions.</p>
              )}

              <p className="text-xs text-slateink-700">
                <span className="font-semibold">Recommended Action:</span> {selected.recommended_action}
              </p>
            </div>
          ) : (
            <p className="text-xs text-slateink-500">No predictions recorded yet.</p>
          )}
        </section>
      </div>
    </div>
  )
}
