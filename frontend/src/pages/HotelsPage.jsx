import React, { useEffect, useState } from 'react'
import { Building2, Edit2, Plus, Trash2 } from 'lucide-react'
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

const EMPTY_FORM = {
  name: '',
  category: 'City Hotel',
  location: '',
  city: '',
  country: 'PRT',
  contact_email: '',
  contact_phone: '',
  total_room_capacity: 20,
  operational_status: 'active',
}

export default function HotelsPage() {
  const { hasRole } = useAuth()
  const canCreateDelete = hasRole('super_admin')
  const canEdit = hasRole('super_admin', 'hotel_manager')

  const [hotels, setHotels] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingHotel, setEditingHotel] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [saving, setSaving] = useState(false)

  const loadHotels = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await api.get('/hotels')
      setHotels(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadHotels()
  }, [])

  const openCreate = () => {
    setEditingHotel(null)
    setForm(EMPTY_FORM)
    setDialogOpen(true)
  }

  const openEdit = (hotel) => {
    setEditingHotel(hotel)
    setForm({
      name: hotel.name,
      category: hotel.category,
      location: hotel.location,
      city: hotel.city,
      country: hotel.country,
      contact_email: hotel.contact_email || '',
      contact_phone: hotel.contact_phone || '',
      total_room_capacity: hotel.total_room_capacity,
      operational_status: hotel.operational_status,
    })
    setDialogOpen(true)
  }

  const handleSave = async (e) => {
    e.preventDefault()
    setSaving(true)
    setError('')
    try {
      const payload = {
        ...form,
        total_room_capacity: Number(form.total_room_capacity),
        contact_email: form.contact_email || null,
      }
      if (editingHotel) {
        await api.patch(`/hotels/${editingHotel.id}`, payload)
      } else {
        await api.post('/hotels', payload)
      }
      setDialogOpen(false)
      await loadHotels()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (hotel) => {
    if (!window.confirm(`Delete property "${hotel.name}"? This is blocked if bookings exist.`)) return
    setError('')
    try {
      await api.delete(`/hotels/${hotel.id}`)
      await loadHotels()
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  const columns = [
    {
      key: 'name',
      label: 'Property',
      sortable: true,
      render: (h) => (
        <div>
          <div className="font-medium text-slateink-900">{h.name}</div>
          <div className="text-xs text-slateink-500">{h.location}</div>
        </div>
      ),
    },
    { key: 'category', label: 'Category', sortable: true },
    {
      key: 'city',
      label: 'Location',
      sortable: true,
      render: (h) => `${h.city}, ${h.country}`,
    },
    {
      key: 'total_room_capacity',
      label: 'Capacity / Rooms',
      type: 'number',
      sortable: true,
      render: (h) => (
        <span className="tabular-nums">
          {h.configured_rooms_count} / {h.total_room_capacity}
        </span>
      ),
    },
    {
      key: 'active_bookings_count',
      label: 'Active Bookings',
      type: 'number',
      sortable: true,
    },
    {
      key: 'operational_status',
      label: 'Status',
      sortable: true,
      render: (h) => <StatusBadge status={h.operational_status} />,
    },
    ...(canEdit
      ? [
          {
            key: 'actions',
            label: 'Actions',
            render: (h) => (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => openEdit(h)}
                  aria-label={`Edit ${h.name}`}
                  className="rounded border border-ivory-300 p-1.5 text-slateink-700 hover:bg-ivory-100"
                >
                  <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
                {canCreateDelete && (
                  <button
                    type="button"
                    onClick={() => handleDelete(h)}
                    aria-label={`Delete ${h.name}`}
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
        title="Hotels & Properties"
        description="Manage hotel properties, categories, operational status, and room capacities."
        actions={
          canCreateDelete && (
            <button
              type="button"
              onClick={openCreate}
              className="inline-flex items-center gap-1.5 rounded-md bg-sage-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-sage-700"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add Hotel
            </button>
          )
        }
      />

      <ErrorBanner error={error} onRetry={loadHotels} />
      {loading ? <LoadingState /> : <SortableTable caption="Hotel properties directory" columns={columns} rows={hotels} rowKey={(h) => h.id} />}

      <NativeDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title={editingHotel ? `Edit ${editingHotel.name}` : 'Add Hotel Property'}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label htmlFor="h-name" className="block text-xs font-medium text-slateink-700">
                Hotel Name
              </label>
              <input
                id="h-name"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="h-cat" className="block text-xs font-medium text-slateink-700">
                Category
              </label>
              <select
                id="h-cat"
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              >
                <option value="City Hotel">City Hotel</option>
                <option value="Resort Hotel">Resort Hotel</option>
              </select>
            </div>

            <div>
              <label htmlFor="h-status" className="block text-xs font-medium text-slateink-700">
                Operational Status
              </label>
              <select
                id="h-status"
                value={form.operational_status}
                onChange={(e) => setForm({ ...form, operational_status: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              >
                <option value="active">Active</option>
                <option value="maintenance">Maintenance</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="h-loc" className="block text-xs font-medium text-slateink-700">
                Street Address / Location
              </label>
              <input
                id="h-loc"
                required
                value={form.location}
                onChange={(e) => setForm({ ...form, location: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="h-city" className="block text-xs font-medium text-slateink-700">
                City
              </label>
              <input
                id="h-city"
                required
                value={form.city}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="h-country" className="block text-xs font-medium text-slateink-700">
                Country Code
              </label>
              <input
                id="h-country"
                required
                value={form.country}
                onChange={(e) => setForm({ ...form, country: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="h-email" className="block text-xs font-medium text-slateink-700">
                Contact Email
              </label>
              <input
                id="h-email"
                type="email"
                value={form.contact_email}
                onChange={(e) => setForm({ ...form, contact_email: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="h-cap" className="block text-xs font-medium text-slateink-700">
                Total Room Capacity
              </label>
              <input
                id="h-cap"
                type="number"
                min={1}
                required
                value={form.total_room_capacity}
                onChange={(e) => setForm({ ...form, total_room_capacity: e.target.value })}
                className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm"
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
            <button
              type="submit"
              disabled={saving}
              className="rounded-md bg-sage-600 px-4 py-2 text-xs font-medium text-white hover:bg-sage-700 disabled:opacity-60"
            >
              {saving ? 'Saving...' : 'Save Property'}
            </button>
          </div>
        </form>
      </NativeDialog>
    </div>
  )
}
