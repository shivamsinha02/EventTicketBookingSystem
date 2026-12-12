import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getApiErrorMessage } from '../api/client'
import { eventsApi } from '../api/resources'
import { useAuth } from '../auth/useAuth'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import type { Event } from '../types/api'

const dateFormatter = new Intl.DateTimeFormat(undefined, {
  dateStyle: 'full',
  timeStyle: 'short',
})

const priceFormatter = new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

export function EventDetailsPage() {
  const { eventId = '' } = useParams()
  const { user } = useAuth()
  const [loadedEvent, setLoadedEvent] = useState<{
    id: string
    event: Event | null
    error: string | null
  } | null>(null)
  const [tickets, setTickets] = useState(1)
  const [isBooking, setIsBooking] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const isLoading = loadedEvent?.id !== eventId
  const event = isLoading ? null : loadedEvent.event
  const loadError = isLoading ? null : loadedEvent.error

  useEffect(() => {
    let active = true
    eventsApi
      .get(eventId)
      .then((result) => {
        if (active) setLoadedEvent({ id: eventId, event: result, error: null })
      })
      .catch((requestError: unknown) => {
        if (active) {
          setLoadedEvent({
            id: eventId,
            event: null,
            error: getApiErrorMessage(
              requestError,
              'Could not load this event.',
            ),
          })
        }
      })
    return () => {
      active = false
    }
  }, [eventId])

  async function bookTickets() {
    if (!event) return
    setError(null)
    setNotice(null)
    setIsBooking(true)
    try {
      await eventsApi.book(event.id, { tickets })
      setNotice('Your booking is confirmed.')
      try {
        setLoadedEvent({
          id: event.id,
          event: await eventsApi.get(event.id),
          error: null,
        })
      } catch (refreshError) {
        setError(
          `Your booking is confirmed, but seat availability could not be refreshed. ${getApiErrorMessage(refreshError)}`,
        )
      }
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Could not complete the booking.'))
    } finally {
      setIsBooking(false)
    }
  }

  if (isLoading) return <Loading label="Loading event details" />
  if (loadError && !event) {
    return (
      <div className="page-shell py-12">
        <ErrorMessage message={loadError} />
      </div>
    )
  }
  if (!event) return null

  return (
    <div className="page-shell py-10 sm:py-14">
      <Link className="text-sm font-semibold text-emerald-800 underline" to="/events">
        Back to events
      </Link>
      <article className="mt-5 overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
        <div
          aria-hidden="true"
          className="relative flex min-h-56 items-end overflow-hidden bg-gradient-to-br from-emerald-950 via-emerald-700 to-lime-500 p-7 sm:min-h-72 sm:p-10"
        >
          <span className="absolute -right-10 -top-20 size-80 rounded-full border-[56px] border-white/10" />
          <div className="relative">
            <span className="rounded-full bg-white/15 px-3 py-1 text-xs font-semibold uppercase tracking-widest text-white">
              {event.category || 'Gathering'}
            </span>
            <h1 className="mt-4 max-w-3xl text-4xl font-semibold tracking-tight text-white sm:text-5xl">
              {event.name}
            </h1>
          </div>
        </div>

        <div className="grid gap-10 p-6 sm:p-10 lg:grid-cols-[1fr_20rem]">
          <div>
            <p className="text-lg font-semibold text-slate-900">
              {event.venue_name}
            </p>
            {event.venue_address && (
              <p className="mt-1 text-slate-600">{event.venue_address}</p>
            )}
            <p className="mt-3 text-slate-600">
              {dateFormatter.format(new Date(event.starts_at))}
            </p>
            {event.description && (
              <p className="mt-7 max-w-2xl whitespace-pre-line leading-7 text-slate-700">
                {event.description}
              </p>
            )}
          </div>

          <aside className="h-fit rounded-2xl bg-slate-50 p-5">
            <p className="text-3xl font-bold text-slate-950">
              {priceFormatter.format(Number(event.ticket_price))}
            </p>
            <p className="mt-1 text-sm text-slate-600">
              {event.remaining_seats} seats remaining
            </p>
            {error && <div className="mt-4"><ErrorMessage message={error} /></div>}
            {notice && (
              <p
                className="mt-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900"
                role="status"
              >
                {notice}
              </p>
            )}
            {user?.role === 'CUSTOMER' && event.status === 'PUBLISHED' && (
              <div className="mt-5 space-y-3">
                <label className="field-label" htmlFor="ticket-quantity">
                  Tickets
                </label>
                <input
                  className="field-input"
                  id="ticket-quantity"
                  max={event.remaining_seats}
                  min={1}
                  onChange={(inputEvent) =>
                    setTickets(Number(inputEvent.target.value))
                  }
                  step={1}
                  type="number"
                  value={tickets}
                />
                <button
                  className="button button-primary w-full justify-center"
                  disabled={
                    isBooking ||
                    event.remaining_seats < 1 ||
                    !Number.isInteger(tickets) ||
                    tickets < 1 ||
                    tickets > event.remaining_seats
                  }
                  onClick={() => void bookTickets()}
                  type="button"
                >
                  {isBooking ? 'Confirming…' : 'Book tickets'}
                </button>
                <p className="text-xs leading-5 text-slate-500">
                  Booking confirms immediately. Payment is not handled in this
                  version.
                </p>
              </div>
            )}
            {user?.role === 'ADMIN' && (
              <Link className="button button-secondary mt-5 w-full justify-center" to="/admin">
                Manage events
              </Link>
            )}
          </aside>
        </div>
      </article>
    </div>
  )
}
