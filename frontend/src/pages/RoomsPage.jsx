import React, { useEffect, useState } from 'react'
import { Edit2, Plus, Trash2 } from 'lucide-react'
import api, { getApiErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import {
  ErrorBanner,
  LoadingState,
  NativeDialog,
  PageHeader,
  SortableTable,
  StatusBadge,
} from '../components/UI'

export default function RoomsPage() {
  const { hasRole } = useAuth()
  const canCreate = hasRole('super_admin', 'hotel_manager')
  const canUpdateStatus = hasRole('super_admin', 'hotel_manager', 'hotel_staff')

  const [rooms, setRooms] = useState([])
  const [hotels, setHotels] = useState([])
  const [filters, setFilters] = useState({ hotel_id: '', maintenance_status: '', check_in: '', check_out: '' })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingRoom, setEditingRoom] = useState(null)
  const [form, setForm] = useState({
    hotel_id: '',
    room_number: '',
    room_type: 'A',
    room_category_name: 'Standard Double',
    floor: 1,
    capacity: 2,
    base_price: 110,
    amenities: 'Wi-Fi, Desk',
    maintenance_status: 'operational',
    notes: '',
  })

  const loadRooms = async () => {
    setLoading(true)
    setError('')
    try {
      const params = {}
      if (filters.hotel_id) params.hotel_id = filters.hotel_id
      if (filters.maintenance_status) params.maintenance_status = filters.maintenance_status
      if (filters.check_in && filters.check_out) {
        params.check_in = filters.check_in
        params.check_out = filters.check_out
      }
      const [rRes, hRes] = await Promise.all([api.get('/rooms', { params }), api.get('/hotels')])
      setRooms(rRes.data)
      setHotels(hRes.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadRooms()
  }, [filters.hotel_id, filters.maintenance_status, filters.check_in, filters.check_out])

  const openCreate = () => {
    setEditingRoom(null)
    setForm({
      hotel_id: hotels[0]?.id || '',
      room_number: '',
      room_type: 'A',
      room_category_name: 'Standard Double',
      floor: 1,
      capacity: 2,
      base_price: 110,
      amenities: 'Wi-Fi, Desk',
      maintenance_status: 'operational',
      notes: '',
    })
    setDialogOpen(true)
  }

  const openEdit = (r) => {
    setEditingRoom(r)
    setForm({
      hotel_id: r.hotel_id,
      room_number: r.room_number,
      room_type: r.room_type,
      room_category_name: r.room_category_name,
      floor: r.floor,
      capacity: r.capacity,
      base_price: r.base_price,
      amenities: (r.amenities || []).join(', '),
      maintenance_status: r.maintenance_status,
      notes: r.notes || '',
    })
    setDialogOpen(true)
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const amenitiesArr = form.amenities
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean)

      if (editingRoom) {
        const payload = canCreate
          ? {
              room_number: form.room_number,
              room_type: form.room_type,
              room_category_name: form.room_category_name,
              floor: Number(form.floor),
              capacity: Number(form.capacity),
              base_price: Number(form.base_price),
              amenities: amenitiesArr,
              maintenance_status: form.maintenance_status,
              notes: form.notes || null,
            }
          : {
              maintenance_status: form.maintenance_status,
              notes: form.notes || null,
            }
        await api.patch(`/rooms/${editingRoom.id}`, payload)
      } else {
        await api.post('/rooms', {
          hotel_id: Number(form.hotel_id),
          room_number: form.room_number,
          room_type: form.room_type,
          room_category_name: form.room_category_name,
          floor: Number(form.floor),
          capacity: Number(form.capacity),
          base_price: Number(form.base_price),
          amenities: amenitiesArr,
          maintenance_status: form.maintenance_status,
          notes: form.notes || null,
        })
      }
      setDialogOpen(false)
      await loadRooms()
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  const handleDelete = async (r) => {
    if (!window.confirm(`Delete room ${r.room_number}?`)) return
    try {
      await api.delete(`/rooms/${r.id}`)
      await loadRooms()
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  const columns = [
    { key: 'room_number', label: 'Room', sortable: true, render: (r) => <span className="font-semibold">#{r.room_number}</span> },
    { key: 'hotel_name', label: 'Hotel', sortable: true },
    {
      key: 'room_category_name',
      label: 'Category / Type',
      sortable: true,
      render: (r) => `${r.room_category_name} (Type ${r.room_type})`,
    },
    { key: 'capacity', label: 'Max Guests', type: 'number', sortable: true },
    { key: 'base_price', label: 'Base ADR', type: 'number', sortable: true, render: (r) => `€${r.base_price.toFixed(2)}` },
    {
      key: 'maintenance_status',
      label: 'Maintenance',
      sortable: true,
      render: (r) => <StatusBadge status={r.maintenance_status} />,
    },
    {
      key: 'is_available_for_dates',
      label: 'Availability',
      sortable: true,
      render: (r) => (
        <span
          className={`inline-flex rounded-md border px-2 py-0.5 text-xs font-medium ${
            r.is_available_for_dates
              ? 'border-sage-100 bg-sage-50 text-sage-700'
              : 'border-red-200 bg-crimson-50 text-crimson-600'
          }`}
        >
          {r.is_available_for_dates ? 'Available' : 'Occupied / Unavailable'}
        </span>
      ),
    },
    ...(canUpdateStatus
      ? [
          {
            key: 'actions',
            label: 'Actions',
            render: (r) => (
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => openEdit(r)}
                  aria-label={`Edit room ${r.room_number}`}
                  className="rounded border border-ivory-300 p-1.5 text-slateink-700 hover:bg-ivory-100"
                >
                  <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
                {canCreate && (
                  <button
                    type="button"
                    onClick={() => handleDelete(r)}
                    aria-label={`Delete room ${r.room_number}`}
                    className="rounded border border-red-200 p-1.5 text-crimson-600 hover:bg-crimson-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                )}
              </div>
            ),
          },
        ]
      : []),
  ]

  return (
    <div>
      <PageHeader
        title="Room Inventory & Availability"
        description="Real-time operational rooms, maintenance status, pricing, and date-range availability."
        actions={
          canCreate && (
            <button
              type="button"
              onClick={openCreate}
              className="inline-flex items-center gap-1.5 rounded-md bg-sage-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-sage-700"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add Room
            </button>
          )
        }
      />

      <ErrorBanner error={error} onRetry={loadRooms} />

      <div className="mb-4 grid grid-cols-1 gap-3 rounded-lg border border-ivory-200 bg-white p-4 sm:grid-cols-4">
        <div>
          <label htmlFor="rf-hotel" className="block text-xs font-medium text-slateink-700">Hotel</label>
          <select
            id="rf-hotel"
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
          <label htmlFor="rf-status" className="block text-xs font-medium text-slateink-700">Maintenance Status</label>
          <select
            id="rf-status"
            value={filters.maintenance_status}
            onChange={(e) => setFilters({ ...filters, maintenance_status: e.target.value })}
            className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs"
          >
            <option value="">All Statuses</option>
            <option value="operational">Operational</option>
            <option value="maintenance">Maintenance</option>
            <option value="out_of_service">Out of Service</option>
          </select>
        </div>
        <div>
          <label htmlFor="rf-cin" className="block text-xs font-medium text-slateink-700">Check-In Date</label>
          <input
            id="rf-cin"
            type="date"
            value={filters.check_in}
            onChange={(e) => setFilters({ ...filters, check_in: e.target.value })}
            className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs"
          />
        </div>
        <div>
          <label htmlFor="rf-cout" className="block text-xs font-medium text-slateink-700">Check-Out Date</label>
          <input
            id="rf-cout"
            type="date"
            value={filters.check_out}
            onChange={(e) => setFilters({ ...filters, check_out: e.target.value })}
            className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs"
          />
        </div>
      </div>

      {loading ? <LoadingState /> : <SortableTable caption="Hotel room inventory" columns={columns} rows={rooms} rowKey={(r) => r.id} />}

      <NativeDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title={editingRoom ? `Edit Room #${editingRoom.room_number}` : 'Add Physical Room'}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {!editingRoom && (
              <div className="sm:col-span-2">
                <label htmlFor="rm-hotel" className="block text-xs font-medium text-slateink-700">Property</label>
                <select
                  id="rm-hotel"
                  required
                  value={form.hotel_id}
                  onChange={(e) => setForm({ ...form, hotel_id: e.target.value })}
                  className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
                >
                  {hotels.map((h) => (
                    <option key={h.id} value={h.id}>{h.name}</option>
                  ))}
                </select>
              </div>
            )}
            <div>
              <label htmlFor="rm-num" className="block text-xs font-medium text-slateink-700">Room Number</label>
              <input
                id="rm-num"
                required
                disabled={!canCreate && Boolean(editingRoom)}
                value={form.room_number}
                onChange={(e) => setForm({ ...form, room_number: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm disabled:bg-ivory-50"
              />
            </div>
            <div>
              <label htmlFor="rm-type" className="block text-xs font-medium text-slateink-700">Room Type Code</label>
              <select
                id="rm-type"
                disabled={!canCreate && Boolean(editingRoom)}
                value={form.room_type}
                onChange={(e) => setForm({ ...form, room_type: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm disabled:bg-ivory-50"
              >
                {['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H'].map((t) => (
                  <option key={t} value={t}>Type {t}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="rm-cat" className="block text-xs font-medium text-slateink-700">Category Name</label>
              <input
                id="rm-cat"
                required
                disabled={!canCreate && Boolean(editingRoom)}
                value={form.room_category_name}
                onChange={(e) => setForm({ ...form, room_category_name: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm disabled:bg-ivory-50"
              />
            </div>
            <div>
              <label htmlFor="rm-cap" className="block text-xs font-medium text-slateink-700">Capacity</label>
              <input
                id="rm-cap"
                type="number"
                min={1}
                required
                disabled={!canCreate && Boolean(editingRoom)}
                value={form.capacity}
                onChange={(e) => setForm({ ...form, capacity: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm disabled:bg-ivory-50"
              />
            </div>
            <div>
              <label htmlFor="rm-price" className="block text-xs font-medium text-slateink-700">Base Price (€)</label>
              <input
                id="rm-price"
                type="number"
                min={0}
                step="0.5"
                required
                disabled={!canCreate && Boolean(editingRoom)}
                value={form.base_price}
                onChange={(e) => setForm({ ...form, base_price: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm disabled:bg-ivory-50"
              />
            </div>
            <div>
              <label htmlFor="rm-maint" className="block text-xs font-medium text-slateink-700">Maintenance Status</label>
              <select
                id="rm-maint"
                value={form.maintenance_status}
                onChange={(e) => setForm({ ...form, maintenance_status: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              >
                <option value="operational">Operational</option>
                <option value="maintenance">Maintenance</option>
                <option value="out_of_service">Out of Service</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label htmlFor="rm-amen" className="block text-xs font-medium text-slateink-700">Amenities (comma-separated)</label>
              <input
                id="rm-amen"
                disabled={!canCreate && Boolean(editingRoom)}
                value={form.amenities}
                onChange={(e) => setForm({ ...form, amenities: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm disabled:bg-ivory-50"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 border-t border-ivory-200 pt-4">
            <button
              type="button"
              onClick={() => setDialogOpen(false)}
              className="rounded-md border border-ivory-300 px-3.5 py-2 text-xs font-medium text-slateink-700 hover:bg-ivory-100"
            >
              Cancel
            </button>
            <button type="submit" className="rounded-md bg-sage-600 px-4 py-2 text-xs font-medium text-white hover:bg-sage-700">
              Save Room
            </button>
          </div>
        </form>
      </NativeDialog>
    </div>
  )
}
