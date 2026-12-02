import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus, Search } from 'lucide-react'
import api, { getApiErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import {
  ErrorBanner,
  LoadingState,
  NativeDialog,
  PageHeader,
  RiskBadge,
  SortableTable,
  StatusBadge,
} from '../components/UI'

export default function BookingsPage() {
  const { hasRole } = useAuth()
  const canOperate = hasRole('super_admin', 'hotel_manager', 'hotel_staff')

  const [bookings, setBookings] = useState([])
  const [hotels, setHotels] = useState([])
  const [guests, setGuests] = useState([])
  const [rooms, setRooms] = useState([])
  const [filters, setFilters] = useState({ search: '', status: '', risk_level: '', hotel_id: '' })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [saving, setSaving] = useState(false)

  const todayStr = new Date().toISOString().slice(0, 10)
  const plus3 = new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 10)

  const [form, setForm] = useState({
    hotel_id: '',
    guest_id: '',
    room_id: '',
    arrival_date: todayStr,
    departure_date: plus3,
    adults: 2,
    children: 0,
    babies: 0,
    meal: 'BB',
    market_segment: 'Online TA',
    distribution_channel: 'TA/TO',
    reserved_room_type: 'A',
    deposit_type: 'No Deposit',
    customer_type: 'Transient',
    adr: 130,
    required_car_parking_spaces: 0,
    total_of_special_requests: 0,
    auto_confirm: false,
    special_notes: '',
  })

  const loadAll = async () => {
    setLoading(true)
    setError('')
    try {
      const params = {}
      if (filters.search) params.search = filters.search
      if (filters.status) params.status = filters.status
      if (filters.risk_level) params.risk_level = filters.risk_level
      if (filters.hotel_id) params.hotel_id = filters.hotel_id

      const reqs = [api.get('/bookings', { params }), api.get('/hotels'), api.get('/rooms')]
      if (canOperate) reqs.push(api.get('/guests'))
      const res = await Promise.all(reqs)
      setBookings(res[0].data)
      setHotels(res[1].data)
      setRooms(res[2].data)
      if (res[3]) setGuests(res[3].data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll()
  }, [filters.status, filters.risk_level, filters.hotel_id])

  const openCreateModal = () => {
    const firstHotelId = hotels[0]?.id || ''
    setForm((prev) => ({
      ...prev,
      hotel_id: firstHotelId,
      guest_id: guests[0]?.id || '',
      room_id: '',
    }))
    setModalOpen(true)
  }

  const handleCreate = async (e) => {
    e.preventDefault()
    setSaving(true)
    setError('')
    try {
      await api.post('/bookings', {
        ...form,
        hotel_id: Number(form.hotel_id),
        guest_id: Number(form.guest_id),
        room_id: form.room_id ? Number(form.room_id) : null,
        adults: Number(form.adults),
        children: Number(form.children),
        babies: Number(form.babies),
        adr: Number(form.adr),
        required_car_parking_spaces: Number(form.required_car_parking_spaces),
        total_of_special_requests: Number(form.total_of_special_requests),
      })
      setModalOpen(false)
      await loadAll()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const columns = [
    {
      key: 'booking_reference',
      label: 'Reference',
      sortable: true,
      render: (b) => (
        <Link to={`/bookings/${b.id}`} className="font-semibold text-sage-700 hover:underline">
          {b.booking_reference}
        </Link>
      ),
    },
    {
      key: 'guest_name',
      label: 'Guest',
      sortable: true,
      render: (b) => (
        <div>
          <div className="font-medium text-slateink-900">{b.guest_name}</div>
          <div className="text-xs text-slateink-500">{b.hotel_name}</div>
        </div>
      ),
    },
    {
      key: 'arrival_date',
      label: 'Stay Dates',
      sortable: true,
      render: (b) => (
        <span className="tabular-nums text-xs">
          {b.arrival_date} → {b.departure_date}
        </span>
      ),
    },
    {
      key: 'room_number',
      label: 'Room',
      render: (b) => (b.room_number ? `#${b.room_number} (${b.reserved_room_type})` : `Type ${b.reserved_room_type}`),
    },
    {
      key: 'estimated_total_revenue',
      label: 'Est. Total',
      type: 'number',
      sortable: true,
      render: (b) => <span className="tabular-nums">€{b.estimated_total_revenue.toFixed(0)}</span>,
    },
    {
      key: 'status',
      label: 'Status',
      sortable: true,
      render: (b) => <StatusBadge status={b.status} />,
    },
    {
      key: 'cancellation_probability',
      label: 'ML Risk',
      type: 'number',
      sortable: true,
      render: (b) => <RiskBadge level={b.risk_level} probability={b.cancellation_probability} />,
    },
    {
      key: 'actions',
      label: 'Details',
      render: (b) => (
        <Link
          to={`/bookings/${b.id}`}
          className="rounded border border-ivory-300 px-2.5 py-1 text-xs font-medium text-slateink-700 hover:bg-ivory-100"
        >
          Open
        </Link>
      ),
    },
  ]

  const hotelRooms = rooms.filter((r) => String(r.hotel_id) === String(form.hotel_id) && r.maintenance_status === 'operational')

  return (
    <div>
      <PageHeader
        title="Bookings Management"
        description="Full booking lifecycle management with automated ML cancellation and no-show scoring."
        actions={
          canOperate && (
            <button
              type="button"
              onClick={openCreateModal}
              className="inline-flex items-center gap-1.5 rounded-md bg-sage-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-sage-700"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              New Booking
            </button>
          )
        }
      />

      <ErrorBanner error={error} onRetry={loadAll} />

      <form
        onSubmit={(e) => {
          e.preventDefault()
          loadAll()
        }}
        className="mb-4 grid grid-cols-1 gap-3 rounded-lg border border-ivory-200 bg-white p-4 sm:grid-cols-5"
      >
        <div className="sm:col-span-2">
          <label htmlFor="bk-search" className="block text-xs font-medium text-slateink-700">Search</label>
          <div className="relative mt-1">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slateink-400" aria-hidden="true" />
            <input
              id="bk-search"
              value={filters.search}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })}
              placeholder="Reference, guest name or email..."
              className="w-full rounded-md border border-ivory-300 py-1.5 pl-8 pr-3 text-xs"
            />
          </div>
        </div>
        <div>
          <label htmlFor="bk-hotel" className="block text-xs font-medium text-slateink-700">Hotel</label>
          <select
            id="bk-hotel"
            value={filters.hotel_id}
            onChange={(e) => setFilters({ ...filters, hotel_id: e.target.value })}
            className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs"
          >
            <option value="">All Hotels</option>
            {hotels.map((h) => (
              <option key={h.id} value={h.id}>{h.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="bk-status" className="block text-xs font-medium text-slateink-700">Status</label>
          <select
            id="bk-status"
            value={filters.status}
            onChange={(e) => setFilters({ ...filters, status: e.target.value })}
            className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs"
          >
            <option value="">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="confirmed">Confirmed</option>
            <option value="checked_in">Checked In</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
            <option value="no_show">No-Show</option>
          </select>
        </div>
        <div>
          <label htmlFor="bk-risk" className="block text-xs font-medium text-slateink-700">Risk Level</label>
          <select
            id="bk-risk"
            value={filters.risk_level}
            onChange={(e) => setFilters({ ...filters, risk_level: e.target.value })}
            className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs"
          >
            <option value="">All Risk Levels</option>
            <option value="high">High Risk</option>
            <option value="medium">Medium Risk</option>
            <option value="low">Low Risk</option>
          </select>
        </div>
      </form>

      {loading ? <LoadingState /> : <SortableTable caption="Bookings ledger" columns={columns} rows={bookings} rowKey={(b) => b.id} />}

      <NativeDialog open={modalOpen} onClose={() => setModalOpen(false)} title="Create Reservation" maxWidth="max-w-2xl">
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="nb-hotel" className="block text-xs font-medium text-slateink-700">Hotel</label>
              <select
                id="nb-hotel"
                required
                value={form.hotel_id}
                onChange={(e) => setForm({ ...form, hotel_id: e.target.value, room_id: '' })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              >
                {hotels.map((h) => (
                  <option key={h.id} value={h.id}>{h.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="nb-guest" className="block text-xs font-medium text-slateink-700">Guest</label>
              <select
                id="nb-guest"
                required
                value={form.guest_id}
                onChange={(e) => setForm({ ...form, guest_id: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              >
                {guests.map((g) => (
                  <option key={g.id} value={g.id}>{g.full_name} ({g.country})</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="nb-arr" className="block text-xs font-medium text-slateink-700">Arrival Date</label>
              <input
                id="nb-arr"
                type="date"
                required
                value={form.arrival_date}
                onChange={(e) => setForm({ ...form, arrival_date: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="nb-dep" className="block text-xs font-medium text-slateink-700">Departure Date</label>
              <input
                id="nb-dep"
                type="date"
                required
                value={form.departure_date}
                onChange={(e) => setForm({ ...form, departure_date: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="nb-room" className="block text-xs font-medium text-slateink-700">Assign Room (Optional)</label>
              <select
                id="nb-room"
                value={form.room_id}
                onChange={(e) => {
                  const chosen = hotelRooms.find((r) => String(r.id) === e.target.value)
                  setForm({
                    ...form,
                    room_id: e.target.value,
                    reserved_room_type: chosen ? chosen.room_type : form.reserved_room_type,
                    adr: chosen ? chosen.base_price : form.adr,
                  })
                }}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              >
                <option value="">Assign at check-in</option>
                {hotelRooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    #{r.room_number} · {r.room_category_name} (€{r.base_price})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="nb-adr" className="block text-xs font-medium text-slateink-700">ADR (€ / night)</label>
              <input
                id="nb-adr"
                type="number"
                min={0}
                step="0.5"
                required
                value={form.adr}
                onChange={(e) => setForm({ ...form, adr: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="nb-seg" className="block text-xs font-medium text-slateink-700">Market Segment</label>
              <select
                id="nb-seg"
                value={form.market_segment}
                onChange={(e) => setForm({ ...form, market_segment: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              >
                <option value="Online TA">Online TA</option>
                <option value="Offline TA/TO">Offline TA/TO</option>
                <option value="Direct">Direct</option>
                <option value="Corporate">Corporate</option>
                <option value="Groups">Groups</option>
              </select>
            </div>
            <div>
              <label htmlFor="nb-dep-type" className="block text-xs font-medium text-slateink-700">Deposit Type</label>
              <select
                id="nb-dep-type"
                value={form.deposit_type}
                onChange={(e) => setForm({ ...form, deposit_type: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              >
                <option value="No Deposit">No Deposit</option>
                <option value="Non Refund">Non Refund</option>
                <option value="Refundable">Refundable</option>
              </select>
            </div>
            <div>
              <label htmlFor="nb-adults" className="block text-xs font-medium text-slateink-700">Adults</label>
              <input
                id="nb-adults"
                type="number"
                min={1}
                value={form.adults}
                onChange={(e) => setForm({ ...form, adults: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="nb-req" className="block text-xs font-medium text-slateink-700">Special Requests</label>
              <input
                id="nb-req"
                type="number"
                min={0}
                value={form.total_of_special_requests}
                onChange={(e) => setForm({ ...form, total_of_special_requests: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-slateink-700">
            <input
              type="checkbox"
              checked={form.auto_confirm}
              onChange={(e) => setForm({ ...form, auto_confirm: e.target.checked })}
            />
            Confirm reservation immediately (instead of Pending)
          </label>

          <div className="flex justify-end gap-2 border-t border-ivory-200 pt-4">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-md border border-ivory-300 px-3.5 py-2 text-xs font-medium text-slateink-700 hover:bg-ivory-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-md bg-sage-600 px-4 py-2 text-xs font-medium text-white hover:bg-sage-700 disabled:opacity-60"
            >
              {saving ? 'Creating & Scoring...' : 'Create & Score Booking'}
            </button>
          </div>
        </form>
      </NativeDialog>
    </div>
  )
}
