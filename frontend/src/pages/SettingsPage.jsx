import React, { useEffect, useState } from 'react'
import api, { getApiErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { ErrorBanner, PageHeader } from '../components/UI'

export default function SettingsPage() {
  const { user, hasRole } = useAuth()
  const canEditThresholds = hasRole('super_admin', 'data_analyst')

  const [thresholds, setThresholds] = useState({ low_max: 0.3, medium_max: 0.65 })
  const [pwd, setPwd] = useState({ current_password: '', new_password: '' })
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    api.get('/models/risk-thresholds').then((res) => setThresholds(res.data)).catch(() => {})
  }, [])

  const saveThresholds = async (e) => {
    e.preventDefault()
    setError('')
    setMessage('')
    try {
      const res = await api.patch('/models/risk-thresholds', {
        low_max: Number(thresholds.low_max),
        medium_max: Number(thresholds.medium_max),
      })
      setThresholds(res.data)
      setMessage('Risk category thresholds updated.')
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  const changePwd = async (e) => {
    e.preventDefault()
    setError('')
    setMessage('')
    try {
      await api.post('/auth/change-password', pwd)
      setPwd({ current_password: '', new_password: '' })
      setMessage('Password updated successfully.')
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  return (
    <div>
      <PageHeader title="Settings" description="Configure ML risk thresholds and manage your account security." />
      <ErrorBanner error={error} />
      {message && (
        <div role="status" className="mb-4 rounded-lg border border-sage-100 bg-sage-50 px-4 py-2.5 text-xs font-medium text-sage-700">
          {message}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-lg border border-ivory-200 bg-white p-5">
          <h2 className="text-sm font-semibold">Configurable Risk Categories</h2>
          <p className="mt-1 text-xs text-slateink-500">
            Low Risk: &lt; {(thresholds.low_max * 100).toFixed(0)}% · Medium Risk: {(thresholds.low_max * 100).toFixed(0)}%–{(thresholds.medium_max * 100).toFixed(0)}% · High Risk: ≥ {(thresholds.medium_max * 100).toFixed(0)}%
          </p>
          <form onSubmit={saveThresholds} className="mt-4 space-y-3">
            <div>
              <label htmlFor="s-low" className="block text-xs font-medium text-slateink-700">Low Risk Upper Threshold (0.05 – 0.60)</label>
              <input id="s-low" type="number" step="0.01" min={0.05} max={0.6} disabled={!canEditThresholds} value={thresholds.low_max} onChange={(e) => setThresholds({ ...thresholds, low_max: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm disabled:bg-ivory-50" />
            </div>
            <div>
              <label htmlFor="s-med" className="block text-xs font-medium text-slateink-700">Medium Risk Upper Threshold (0.20 – 0.95)</label>
              <input id="s-med" type="number" step="0.01" min={0.2} max={0.95} disabled={!canEditThresholds} value={thresholds.medium_max} onChange={(e) => setThresholds({ ...thresholds, medium_max: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm disabled:bg-ivory-50" />
            </div>
            {canEditThresholds && (
              <button type="submit" className="rounded-md bg-sage-600 px-4 py-2 text-xs font-medium text-white hover:bg-sage-700">
                Save Thresholds
              </button>
            )}
          </form>
        </section>

        <section className="rounded-lg border border-ivory-200 bg-white p-5">
          <h2 className="text-sm font-semibold">Account Security ({user?.email})</h2>
          <form onSubmit={changePwd} className="mt-4 space-y-3">
            <div>
              <label htmlFor="cp-cur" className="block text-xs font-medium text-slateink-700">Current Password</label>
              <input id="cp-cur" type="password" required autoComplete="current-password" value={pwd.current_password} onChange={(e) => setPwd({ ...pwd, current_password: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label htmlFor="cp-new" className="block text-xs font-medium text-slateink-700">New Password (min 8 characters)</label>
              <input id="cp-new" type="password" required minLength={8} autoComplete="new-password" value={pwd.new_password} onChange={(e) => setPwd({ ...pwd, new_password: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm" />
            </div>
            <button type="submit" className="rounded-md border border-ivory-300 px-4 py-2 text-xs font-medium text-slateink-800 hover:bg-ivory-100">
              Update Password
            </button>
          </form>
        </section>
      </div>
    </div>
  )
}
