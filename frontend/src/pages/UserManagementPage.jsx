import React, { useEffect, useState } from 'react'
import { Edit2, Plus } from 'lucide-react'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, LoadingState, NativeDialog, PageHeader, SortableTable, StatusBadge } from '../components/UI'

export default function UserManagementPage() {
  const [users, setUsers] = useState([])
  const [roles, setRoles] = useState([])
  const [hotels, setHotels] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState({
    email: '',
    full_name: '',
    password: '',
    role_name: 'hotel_staff',
    assigned_hotel_id: '',
    is_active: true,
  })

  const loadData = async () => {
    setLoading(true)
    setError('')
    try {
      const [uRes, rRes, hRes] = await Promise.all([api.get('/users'), api.get('/roles'), api.get('/hotels')])
      setUsers(uRes.data)
      setRoles(rRes.data)
      setHotels(hRes.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const openCreate = () => {
    setEditing(null)
    setForm({ email: '', full_name: '', password: '', role_name: 'hotel_staff', assigned_hotel_id: hotels[0]?.id || '', is_active: true })
    setDialogOpen(true)
  }

  const openEdit = (u) => {
    setEditing(u)
    setForm({
      email: u.email,
      full_name: u.full_name,
      password: '',
      role_name: u.role.name,
      assigned_hotel_id: u.assigned_hotel_id || '',
      is_active: u.is_active,
    })
    setDialogOpen(true)
  }

  const handleSave = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const hotelId = form.assigned_hotel_id ? Number(form.assigned_hotel_id) : null
      if (editing) {
        const payload = {
          full_name: form.full_name,
          role_name: form.role_name,
          assigned_hotel_id: hotelId,
          is_active: form.is_active,
        }
        if (form.password) payload.password = form.password
        await api.patch(`/users/${editing.id}`, payload)
      } else {
        await api.post('/users', {
          email: form.email,
          full_name: form.full_name,
          password: form.password,
          role_name: form.role_name,
          assigned_hotel_id: hotelId,
          is_active: form.is_active,
        })
      }
      setDialogOpen(false)
      await loadData()
    } catch (err) {
      setError(getApiErrorMessage(err))
    }
  }

  const columns = [
    { key: 'full_name', label: 'User', sortable: true, render: (u) => <div><div className="font-medium">{u.full_name}</div><div className="text-xs text-slateink-500">{u.email}</div></div> },
    { key: 'role', label: 'Role', render: (u) => u.role?.display_name },
    { key: 'assigned_hotel_name', label: 'Assigned Hotel', render: (u) => u.assigned_hotel_name || 'All Properties' },
    { key: 'is_active', label: 'Status', render: (u) => <StatusBadge status={u.is_active ? 'active' : 'inactive'} /> },
    {
      key: 'actions',
      label: 'Actions',
      render: (u) => (
        <button type="button" onClick={() => openEdit(u)} aria-label={`Edit ${u.full_name}`} className="rounded border border-ivory-300 p-1.5 hover:bg-ivory-100">
          <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        title="User & Role Management"
        description="Manage RBAC accounts, hotel scoping assignments, and account status (Super Admin only)."
        actions={
          <button type="button" onClick={openCreate} className="inline-flex items-center gap-1.5 rounded-md bg-sage-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-sage-700">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add User
          </button>
        }
      />
      <ErrorBanner error={error} onRetry={loadData} />
      {loading ? <LoadingState /> : <SortableTable caption="Platform user directory" columns={columns} rows={users} rowKey={(u) => u.id} />}

      <NativeDialog open={dialogOpen} onClose={() => setDialogOpen(false)} title={editing ? `Edit ${editing.full_name}` : 'Create User'}>
        <form onSubmit={handleSave} className="space-y-3">
          {!editing && (
            <div>
              <label htmlFor="u-email" className="block text-xs font-medium text-slateink-700">Email</label>
              <input id="u-email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm" />
            </div>
          )}
          <div>
            <label htmlFor="u-name" className="block text-xs font-medium text-slateink-700">Full Name</label>
            <input id="u-name" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label htmlFor="u-pwd" className="block text-xs font-medium text-slateink-700">{editing ? 'New Password (optional)' : 'Password (min 8 chars)'}</label>
            <input id="u-pwd" type="password" minLength={8} required={!editing} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="u-role" className="block text-xs font-medium text-slateink-700">Role</label>
              <select id="u-role" value={form.role_name} onChange={(e) => setForm({ ...form, role_name: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm">
                {roles.map((r) => <option key={r.id} value={r.name}>{r.display_name}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="u-hotel" className="block text-xs font-medium text-slateink-700">Assigned Hotel</label>
              <select id="u-hotel" value={form.assigned_hotel_id} onChange={(e) => setForm({ ...form, assigned_hotel_id: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-3 py-2 text-sm">
                <option value="">All Properties (Admin/Analyst)</option>
                {hotels.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
              </select>
            </div>
          </div>
          <label className="flex items-center gap-2 text-xs text-slateink-700">
            <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
            Account active
          </label>
          <div className="flex justify-end gap-2 border-t border-ivory-200 pt-3">
            <button type="button" onClick={() => setDialogOpen(false)} className="rounded-md border border-ivory-300 px-3.5 py-2 text-xs font-medium">Cancel</button>
            <button type="submit" className="rounded-md bg-sage-600 px-4 py-2 text-xs font-medium text-white">Save User</button>
          </div>
        </form>
      </NativeDialog>
    </div>
  )
}
