import React, { useEffect, useState } from 'react'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, KpiMetric, LoadingState, PageHeader, SortableTable } from '../components/UI'

export default function ModelPerformancePage() {
  const [evalData, setEvalData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .get('/models/evaluation')
      .then((res) => setEvalData(res.data))
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <LoadingState message="Loading ML evaluation benchmarks..." />

  const meta = evalData?.metadata || {}
  const canc = meta.cancellation_model || {}
  const audit = meta.dataset_audit || {}
  const hm = canc.holdout_metrics || {}

  const columns = [
    { key: 'algorithm', label: 'Algorithm', sortable: true, render: (r) => <span className="font-medium">{r.algorithm}</span> },
    { key: 'acc', label: 'Holdout Acc', type: 'number', sortable: true, sortValue: (r) => r.holdout_metrics.accuracy, render: (r) => `${(r.holdout_metrics.accuracy * 100).toFixed(2)}%` },
    { key: 'auc', label: 'ROC-AUC', type: 'number', sortable: true, sortValue: (r) => r.holdout_metrics.roc_auc, render: (r) => r.holdout_metrics.roc_auc },
    { key: 'pr', label: 'PR-AUC', type: 'number', sortable: true, sortValue: (r) => r.holdout_metrics.pr_auc, render: (r) => r.holdout_metrics.pr_auc },
    { key: 'f1', label: 'F1-Score', type: 'number', sortable: true, sortValue: (r) => r.holdout_metrics.f1_score, render: (r) => r.holdout_metrics.f1_score },
    { key: 'dedup', label: 'Dedup Acc', type: 'number', sortable: true, sortValue: (r) => r.dedup_holdout_metrics.accuracy, render: (r) => `${(r.dedup_holdout_metrics.accuracy * 100).toFixed(2)}%` },
  ]

  return (
    <div>
      <PageHeader
        title="Model Performance & Leakage Audit"
        description="Verified chronological holdout evaluation (Apr–Aug 2017) with all post-outcome leakage corrected."
      />
      <ErrorBanner error={error} />

      <div className="space-y-6">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <KpiMetric label="Selected Model" value={canc.selected_algorithm || '—'} tone="sage" />
          <KpiMetric label="Holdout ROC-AUC" value={hm.roc_auc ?? '—'} tone="steel" />
          <KpiMetric label="Holdout Accuracy" value={hm.accuracy ? `${(hm.accuracy * 100).toFixed(2)}%` : '—'} />
          <KpiMetric label="Holdout Precision" value={hm.precision ? `${(hm.precision * 100).toFixed(1)}%` : '—'} />
        </div>

        <section className="rounded-lg border border-ivory-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slateink-900">ML Leakage Audit &amp; Corrections Applied</h2>
          <p className="mt-1 text-xs text-slateink-500">
            Train split: {audit.train_records?.toLocaleString()} rows (&lt; {audit.chronological_cutoff}) ·
            Chronological Holdout: {audit.holdout_records?.toLocaleString()} rows (deduplicated: {audit.dedup_holdout_records?.toLocaleString()})
          </p>
          <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slateink-700">
            {(audit.leakage_fixes || []).map((fix, i) => (
              <li key={i}>{fix}</li>
            ))}
          </ul>
          <p className="mt-3 rounded-md bg-ivory-50 px-3 py-2 text-[11px] text-slateink-600">
            Note on historical notebook: {canc.notebook_historical_accuracies?.note}
          </p>
        </section>

        <SortableTable
          caption="Leakage-free model comparison on chronological holdout"
          columns={columns}
          rows={canc.all_candidates || []}
          rowKey={(r) => r.algorithm}
        />
      </div>
    </div>
  )
}
