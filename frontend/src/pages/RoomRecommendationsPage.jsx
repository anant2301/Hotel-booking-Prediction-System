import React, { useEffect, useState } from 'react'
import { Sparkles } from 'lucide-react'
import api, { getApiErrorMessage } from '../api/client'
import { ErrorBanner, LoadingState, PageHeader } from '../components/UI'

export default function RoomRecommendationsPage() {
  const today = new Date().toISOString().slice(0, 10)
  const plus3 = new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 10)

  const [hotels, setHotels] = useState([])
  const [guests, setGuests] = useState([])
  const [query, setQuery] = useState({
    hotel_id: '',
    guest_id: '',
    check_in_date: today,
    check_out_date: plus3,
    guest_count: 2,
    preferred_room_type: '',
    max_adr: '',
  })
  const [recs, setRecs] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([api.get('/hotels'), api.get('/guests')])
      .then(([hRes, gRes]) => {
        setHotels(hRes.data)
        setGuests(gRes.data)
      })
      .catch(() => {})
  }, [])

  const searchRooms = async (e) => {
    e?.preventDefault()
    setLoading(true)
    setError('')
    try {
      const params = {
        check_in_date: query.check_in_date,
        check_out_date: query.check_out_date,
        guest_count: Number(query.guest_count),
      }
      if (query.hotel_id) params.hotel_id = query.hotel_id
      if (query.guest_id) params.guest_id = query.guest_id
      if (query.preferred_room_type) params.preferred_room_type = query.preferred_room_type
      if (query.max_adr) params.max_adr = query.max_adr

      const res = await api.get('/rooms/recommendations', { params })
      setRecs(res.data)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    searchRooms()
  }, [])

  return (
    <div>
      <PageHeader
        title="Smart Room Recommendations"
        description="Recommend available operational rooms based on guest count, preferences, ADR budget, and non-overlapping booking dates."
      />
      <ErrorBanner error={error} />

      <form onSubmit={searchRooms} className="mb-6 grid grid-cols-1 gap-3 rounded-lg border border-ivory-200 bg-white p-4 sm:grid-cols-6">
        <div>
          <label htmlFor="rr-cin" className="block text-xs font-medium text-slateink-700">Check-In</label>
          <input id="rr-cin" type="date" required value={query.check_in_date} onChange={(e) => setQuery({ ...query, check_in_date: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
        </div>
        <div>
          <label htmlFor="rr-cout" className="block text-xs font-medium text-slateink-700">Check-Out</label>
          <input id="rr-cout" type="date" required value={query.check_out_date} onChange={(e) => setQuery({ ...query, check_out_date: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
        </div>
        <div>
          <label htmlFor="rr-guests" className="block text-xs font-medium text-slateink-700">Guests</label>
          <input id="rr-guests" type="number" min={1} max={20} value={query.guest_count} onChange={(e) => setQuery({ ...query, guest_count: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs" />
        </div>
        <div>
          <label htmlFor="rr-hotel" className="block text-xs font-medium text-slateink-700">Hotel</label>
          <select id="rr-hotel" value={query.hotel_id} onChange={(e) => setQuery({ ...query, hotel_id: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
            <option value="">Any Property</option>
            {hotels.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="rr-guest" className="block text-xs font-medium text-slateink-700">Guest Profile</label>
          <select id="rr-guest" value={query.guest_id} onChange={(e) => setQuery({ ...query, guest_id: e.target.value })} className="mt-1 w-full rounded-md border border-ivory-300 px-2.5 py-1.5 text-xs">
            <option value="">Walk-in / Any</option>
            {guests.map((g) => <option key={g.id} value={g.id}>{g.full_name}</option>)}
          </select>
        </div>
        <div className="flex items-end">
          <button type="submit" className="inline-flex w-full items-center justify-center gap-1.5 rounded-md bg-sage-600 px-3 py-2 text-xs font-medium text-white hover:bg-sage-700">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Find Rooms
          </button>
        </div>
      </form>

      {loading ? (
        <LoadingState />
      ) : recs.length === 0 ? (
        <div className="rounded-lg border border-ivory-200 bg-white p-8 text-center text-xs text-slateink-500">
          No operational rooms are available matching these criteria and dates.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {recs.map((r) => (
            <div key={r.room_id} className="rounded-lg border border-ivory-200 bg-white p-4">
              <div className="flex items-start justify-between">
                <div>
                  <div className="text-sm font-semibold text-slateink-900">
                    Room #{r.room_number} · {r.room_category_name}
                  </div>
                  <div className="text-xs text-slateink-500">
                    {r.hotel_name} · Type {r.room_type} · Up to {r.capacity} guests
                  </div>
                </div>
                <span className="rounded-md bg-sage-50 px-2 py-0.5 text-xs font-semibold text-sage-700 tabular-nums">
                  {r.match_score}% fit
                </span>
              </div>
              <div className="mt-3 text-base font-semibold text-slateink-900 tabular-nums">
                €{r.base_price.toFixed(2)} <span className="text-xs font-normal text-slateink-500">/ night</span>
              </div>
              <div className="mt-2 flex flex-wrap gap-1">
                {r.amenities.map((a) => (
                  <span key={a} className="rounded bg-ivory-100 px-2 py-0.5 text-[11px] text-slateink-700">{a}</span>
                ))}
              </div>
              <ul className="mt-3 space-y-1 border-t border-ivory-200 pt-2.5 text-[11px] text-slateink-600">
                {r.reasons.map((reason, idx) => (
                  <li key={idx}>• {reason}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
