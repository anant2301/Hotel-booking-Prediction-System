import React, { useEffect, useState } from 'react'
import { Download, FileText } from 'lucide-react'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, LoadingState, PageHeader } from '../components/UI'

export default function ReportsPage() {
  const [reports, setReports] = useState([])
  const [hotels, setHotels] = useState([])
  const [hotelId, setHotelId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([api.get('/reports/types'), api.get('/hotels')])
      .then(([rRes, hRes]) => {
        setReports(rRes.data.reports || [])
        setHotels(hRes.data || [])
      })
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [])

  const downloadReport = async (key, format) => {
    setError('')
    try {
      const params = { format }
      if (hotelId) params.hotel_id = hotelId
      const res = await api.get(`/reports/${key}`, { params, responseType: 'blob' })
      const url = URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = url
      a.download = `staysense_${key}.${format}`
      a.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  return (
    <div>
      <PageHeader
        title="Reports & Exports"
        description="Generate live PDF executive reports (ReportLab) and CSV data exports (Pandas) across all operational and ML modules."
        actions={
          <select aria-label="Scope hotel" value={hotelId} onChange={(e) => setHotelId(e.target.value)} className="rounded-md border border-ivory-300 bg-white px-3 py-1.5 text-xs">
            <option value="">All Accessible Properties</option>
            {hotels.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
          </select>
        }
      />
      <ErrorBanner error={error} />

      {loading ? (
        <LoadingState />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {reports.map((rep) => (
            <div key={rep.key} className="flex flex-col justify-between rounded-lg border border-ivory-200 bg-white p-5">
              <div>
                <div className="flex items-center gap-2 text-sm font-semibold text-slateink-900">
                  <FileText className="h-4 w-4 text-sage-600" aria-hidden="true" />
                  <span>{rep.label}</span>
                </div>
                <p className="mt-1.5 text-xs text-slateink-500">{rep.description}</p>
              </div>
              <div className="mt-4 flex gap-2 border-t border-ivory-200 pt-3">
                <button
                  type="button"
                  onClick={() => downloadReport(rep.key, 'pdf')}
                  className="inline-flex items-center gap-1.5 rounded-md bg-sage-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sage-700"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  Download PDF
                </button>
                <button
                  type="button"
                  onClick={() => downloadReport(rep.key, 'csv')}
                  className="inline-flex items-center gap-1.5 rounded-md border border-ivory-300 bg-white px-3 py-1.5 text-xs font-medium text-slateink-700 hover:bg-ivory-100"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  Export CSV
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
