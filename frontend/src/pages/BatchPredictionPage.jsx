import React, { useState } from 'react'
import { Download, FileUp } from 'lucide-react'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, KpiMetric, PageHeader, RiskBadge, SortableTable } from '../components/UI'

export default function BatchPredictionPage() {
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleUpload = async (e) => {
    e.preventDefault()
    if (!file) return
    setLoading(true)
    setError('')
    try {
      const fd = new FormData()
      fd.append('file', file)
      const res = await api.post('/predictions/batch', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setResult(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  const downloadFile = async (url, filename) => {
    try {
      const res = await api.get(url, { responseType: 'blob' })
      const blobUrl = URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = blobUrl
      a.download = filename
      a.click()
      URL.revokeObjectURL(blobUrl)
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  const columns = [
    { key: 'row_index', label: 'Row #', type: 'number', sortable: true },
    { key: 'hotel', label: 'Hotel', sortable: true },
    { key: 'arrival_date_month', label: 'Month', sortable: true },
    { key: 'lead_time', label: 'Lead (d)', type: 'number', sortable: true },
    { key: 'adr', label: 'ADR (€)', type: 'number', sortable: true },
    { key: 'deposit_type', label: 'Deposit', sortable: true },
    {
      key: 'cancellation_probability',
      label: 'Probability',
      type: 'number',
      sortable: true,
      render: (r) => <RiskBadge level={r.risk_level} probability={r.cancellation_probability} />,
    },
    { key: 'predicted_outcome', label: 'Outcome', sortable: true },
    { key: 'top_factor', label: 'Primary Factor', render: (r) => <span className="text-xs text-slateink-600">{r.top_factor || '—'}</span> },
  ]

  return (
    <div>
      <PageHeader
        title="Batch CSV Prediction"
        description="Upload a booking CSV file for strict schema validation and batch scoring via the production ML pipeline."
        actions={
          <button
            type="button"
            onClick={() => downloadFile('/predictions/template', 'sample_bookings_template.csv')}
            className="inline-flex items-center gap-1.5 rounded-md border border-ivory-300 bg-white px-3 py-1.5 text-xs font-medium text-slateink-700 hover:bg-ivory-100"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Download CSV Template
          </button>
        }
      />
      <ErrorBanner error={error} />

      <form onSubmit={handleUpload} className="mb-6 rounded-lg border border-ivory-200 bg-white p-5">
        <label htmlFor="csv-upload" className="block text-xs font-medium text-slateink-700">
          Select Booking CSV File (max 10 MB)
        </label>
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <input
            id="csv-upload"
            type="file"
            accept=".csv,text/csv"
            required
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="text-xs text-slateink-700 file:mr-3 file:rounded-md file:border file:border-ivory-300 file:bg-ivory-50 file:px-3 file:py-1.5 file:text-xs file:font-medium"
          />
          <button
            type="submit"
            disabled={loading || !file}
            className="inline-flex items-center gap-1.5 rounded-md bg-sage-600 px-4 py-2 text-xs font-medium text-white hover:bg-sage-700 disabled:opacity-60"
          >
            <FileUp className="h-3.5 w-3.5" aria-hidden="true" />
            {loading ? 'Validating & Scoring...' : 'Upload & Score Batch'}
          </button>
        </div>
      </form>

      {result && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-slateink-900">Batch Summary ({result.batch_id})</h2>
            {result.valid_rows_processed > 0 && (
              <button
                type="button"
                onClick={() => downloadFile(`/predictions/batch/${result.batch_id}/download`, `${result.batch_id}_predictions.csv`)}
                className="inline-flex items-center gap-1.5 rounded-md border border-sage-600 bg-sage-50 px-3 py-1.5 text-xs font-medium text-sage-700 hover:bg-sage-100"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                Export Scored CSV
              </button>
            )}
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <KpiMetric label="Uploaded Rows" value={result.total_rows_uploaded} />
            <KpiMetric label="Valid Scored" value={result.valid_rows_processed} tone="sage" />
            <KpiMetric label="Invalid Rows" value={result.invalid_rows_count} tone={result.invalid_rows_count > 0 ? 'crimson' : 'neutral'} />
            <KpiMetric label="High Risk" value={result.summary.high_risk_count} tone="crimson" />
            <KpiMetric label="Avg Probability" value={`${((result.summary.average_cancellation_probability || 0) * 100).toFixed(1)}%`} />
          </div>

          {result.validation_errors?.length > 0 && (
            <div className="rounded-lg border border-amber-200 bg-ochre-50 p-4 text-xs text-ochre-600">
              <div className="font-semibold">Row-Level Validation Errors</div>
              <ul className="mt-2 list-disc space-y-1 pl-4">
                {result.validation_errors.map((ve) => (
                  <li key={ve.row}>
                    Row {ve.row}: {ve.errors.join('; ')}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <SortableTable caption="Batch prediction results" columns={columns} rows={result.results} rowKey={(r) => r.row_index} />
        </div>
      )}
    </div>
  )
}
