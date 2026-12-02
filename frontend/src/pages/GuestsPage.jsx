import React, { useEffect, useState } from 'react'
import { Plus, Search } from 'lucide-react'
import api, { getApiErrorMessage } from '../api/client'
import {
  ErrorBanner,
  LoadingState,
  NativeDialog,
  PageHeader,
  SortableTable,
} from '../components/UI'

export default function GuestsPage() {
  const [guests, setGuests] = useState([])
  const [search, setSearch] = useState('')
  const [repeatedOnly, setRepeatedOnly] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedGuest, setSelectedGuest] = useState(null)
  const [guestDetail, setGuestDetail] = useState(null)
  const [createOpen, setCreateOpen] = useState(false)
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    country: 'PRT',
    notes: '',
  })

  const loadGuests = async () => {
    setLoading(true)
    setError('')
    try {
      const params = {}
      if (search) params.search = search
      if (repeatedOnly) params.repeated_only = true
      const res = await api.get('/guests', { params })
      setGuests(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadGuests()
  }, [repeatedOnly])

  const openProfile = async (guest) => {
    setSelectedGuest(guest)
    setGuestDetail(null)
    try {
      const res = await api.get(`/guests/${guest.id}`)
      setGuestDetail(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  const handleCreate = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await api.post('/guests', form)
      setCreateOpen(false)
      setForm({ full_name: '', email: '', phone: '', country: 'PRT', notes: '' })
      await loadGuests()
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  const columns = [
    {
      key: 'full_name',
      label: 'Guest',
      sortable: true,
      render: (g) => (
        <div>
          <div className="font-medium text-slateink-900">{g.full_name}</div>
          <div className="text-xs text-slateink-500">{g.email}</div>
        </div>
      ),
    },
    { key: 'country', label: 'Country', sortable: true },
    {
      key: 'is_repeated_guest',
      label: 'Loyalty',
      render: (g) => (g.is_repeated_guest ? 'Repeated Guest' : 'First-Time'),
    },
    { key: 'previous_bookings_not_canceled', label: 'Completed Stays', type: 'number', sortable: true },
    { key: 'previous_cancellations', label: 'Prior Cancellations', type: 'number', sortable: true },
    { key: 'total_operational_bookings', label: 'DB Bookings', type: 'number', sortable: true },
    {
      key: 'actions',
      label: 'Profile',
      render: (g) => (
        <button
          type="button"
          onClick={() => openProfile(g)}
          className="rounded border border-ivory-300 px-2.5 py-1 text-xs font-medium text-slateink-700 hover:bg-ivory-100"
        >
          View History
        </button>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        title="Guests Directory"
        description="Guest profiles, historical cancellation behavior, and stay preferences (role-restricted PII)."
        actions={
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-md bg-sage-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-sage-700"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add Guest
          </button>
        }
      />

      <ErrorBanner error={error} onRetry={loadGuests} />

      <form
        onSubmit={(e) => {
          e.preventDefault()
          loadGuests()
        }}
        className="mb-4 flex flex-wrap items-center gap-3 rounded-lg border border-ivory-200 bg-white p-4"
      >
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slateink-400" aria-hidden="true" />
          <input
            aria-label="Search guests"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by guest name, email, or country..."
            className="w-full rounded-md border border-ivory-300 py-1.5 pl-8 pr-3 text-xs"
          />
        </div>
        <label className="flex items-center gap-2 text-xs text-slateink-700">
          <input
            type="checkbox"
            checked={repeatedOnly}
            onChange={(e) => setRepeatedOnly(e.target.checked)}
          />
          Repeated guests only
        </label>
        <button type="submit" className="rounded-md border border-ivory-300 px-3 py-1.5 text-xs font-medium hover:bg-ivory-100">
          Search
        </button>
      </form>

      {loading ? <LoadingState /> : <SortableTable caption="Guest profiles" columns={columns} rows={guests} rowKey={(g) => g.id} />}

      <NativeDialog open={createOpen} onClose={() => setCreateOpen(false)} title="Create Guest Profile">
        <form onSubmit={handleCreate} className="space-y-3">
          <div>
            <label htmlFor="g-name" className="block text-xs font-medium text-slateink-700">Full Name</label>
            <input id="g-name" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label htmlFor="g-email" className="block text-xs font-medium text-slateink-700">Email</label>
            <input id="g-email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="g-phone" className="block text-xs font-medium text-slateink-700">Phone</label>
              <input id="g-phone" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label htmlFor="g-country" className="block text-xs font-medium text-slateink-700">Country Code</label>
              <input id="g-country" required value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm" />
            </div>
          </div>
          <div>
            <label htmlFor="g-notes" className="block text-xs font-medium text-slateink-700">Notes</label>
            <textarea id="g-notes" rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm" />
          </div>
          <div className="flex justify-end gap-2 pt-3 border-t border-ivory-200">
            <button type="button" onClick={() => setCreateOpen(false)} className="rounded-md border border-ivory-300 px-3.5 py-2 text-xs font-medium">Cancel</button>
            <button type="submit" className="rounded-md bg-sage-600 px-4 py-2 text-xs font-medium text-white">Save Guest</button>
          </div>
        </form>
      </NativeDialog>

      <NativeDialog
        open={Boolean(selectedGuest)}
        onClose={() => setSelectedGuest(null)}
        title={selectedGuest ? `Guest History — ${selectedGuest.full_name}` : 'Guest History'}
        maxWidth="max-w-2xl"
      >
        {guestDetail ? (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-lg bg-ivory-50 p-3">
              <div><span className="text-slateink-500">Email:</span> {guestDetail.guest.email}</div>
              <div><span className="text-slateink-500">Phone:</span> {guestDetail.guest.phone || '—'}</div>
              <div><span className="text-slateink-500">Prior Cancellations:</span> {guestDetail.guest.previous_cancellations}</div>
              <div><span className="text-slateink-500">Completed Stays:</span> {guestDetail.guest.previous_bookings_not_canceled}</div>
            </div>
            <h3 className="font-semibold text-slateink-900">Operational Booking History</h3>
            {guestDetail.bookings.length ? (
              <ul className="divide-y divide-ivory-200">
                {guestDetail.bookings.map((b) => (
                  <li key={b.id} className="flex items-center justify-between py-2">
                    <div>
                      <span className="font-medium text-slateink-900">{b.booking_reference}</span> · {b.hotel_name} ({b.arrival_date})
                    </div>
                    <span className="font-medium capitalize text-slateink-700">{b.status.replace('_', ' ')}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-slateink-500">No bookings recorded yet.</p>
            )}
          </div>
        ) : (
          <LoadingState message="Loading guest bookings..." />
        )}
      </NativeDialog>
    </div>
  )
}
