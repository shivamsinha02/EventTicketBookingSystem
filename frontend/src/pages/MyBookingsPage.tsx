import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getApiErrorMessage } from '../api/client'
import { bookingsApi } from '../api/resources'
import { EmptyState } from '../components/EmptyState'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import type { Booking } from '../types/api'

const dateFormatter = new Intl.DateTimeFormat(undefined, {
  dateStyle: 'medium',
  timeStyle: 'short',
})

const priceFormatter = new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

export function MyBookingsPage() {
  const [bookings, setBookings] = useState<Booking[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [cancellingId, setCancellingId] = useState<string | null>(null)

  async function loadBookings() {
    try {
      setBookings(await bookingsApi.mine())
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Could not load your bookings.'))
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    bookingsApi
      .mine()
      .then((result) => {
        if (active) setBookings(result)
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(
            getApiErrorMessage(requestError, 'Could not load your bookings.'),
          )
        }
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  function retryBookings() {
    setIsLoading(true)
    setError(null)
    void loadBookings()
  }

  async function cancelBooking(bookingId: string) {
    setError(null)
    setNotice(null)
    setCancellingId(bookingId)
    try {
      const updatedBooking = await bookingsApi.cancel(bookingId)
      setBookings((current) =>
        current.map((booking) =>
          booking.id === updatedBooking.id ? updatedBooking : booking,
        ),
      )
      setNotice('Booking cancelled. The event’s available seat count is restored.')
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Could not cancel this booking.'))
    } finally {
      setCancellingId(null)
    }
  }

  return (
    <div className="page-shell py-10 sm:py-14">
      <p className="eyebrow">Your account</p>
      <h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-950">
        My bookings
      </h1>
      <p className="mt-2 text-sm text-slate-600">
        Review your confirmed tickets. Cancellation is only available before
        an event begins.
      </p>

      {notice && (
        <p
          className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900"
          role="status"
        >
          {notice}
        </p>
      )}
      {error && (
        <div className="mt-6">
          <ErrorMessage message={error} onRetry={retryBookings} />
        </div>
      )}
      {isLoading ? (
        <Loading label="Loading your bookings" />
      ) : !error && bookings.length === 0 ? (
        <div className="mt-8">
          <EmptyState title="You have no bookings yet">
            <p>Find an event and reserve your tickets when you are ready.</p>
            <Link className="button button-primary mt-5" to="/events">
              Explore events
            </Link>
          </EmptyState>
        </div>
      ) : (
        <div className="mt-8 space-y-4">
          {bookings.map((booking) => (
            <article
              className="flex flex-col gap-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center sm:justify-between"
              key={booking.id}
            >
              <div>
                <div className="flex flex-wrap items-center gap-3">
                  <h2 className="font-semibold text-slate-950">
                    {booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'}
                  </h2>
                  <span
                    className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                      booking.status === 'CONFIRMED'
                        ? 'bg-emerald-100 text-emerald-900'
                        : 'bg-slate-100 text-slate-700'
                    }`}
                  >
                    {booking.status}
                  </span>
                </div>
                <p className="mt-2 text-sm text-slate-600">
                  Event reference{' '}
                  <Link
                    className="font-medium text-emerald-800 underline"
                    to={`/events/${booking.event_id}`}
                  >
                    {booking.event_id}
                  </Link>
                </p>
                <p className="mt-1 text-sm text-slate-500">
                  Booked {dateFormatter.format(new Date(booking.booked_at))}
                </p>
              </div>
              <div className="flex flex-col gap-3 sm:items-end">
                <p className="text-lg font-bold text-slate-950">
                  {priceFormatter.format(Number(booking.total_price))}
                </p>
                {booking.status === 'CONFIRMED' && (
                  <button
                    className="button button-danger"
                    disabled={cancellingId === booking.id}
                    onClick={() => void cancelBooking(booking.id)}
                    type="button"
                  >
                    {cancellingId === booking.id ? 'Cancelling…' : 'Cancel booking'}
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
