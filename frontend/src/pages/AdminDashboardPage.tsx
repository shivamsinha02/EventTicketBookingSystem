import { useEffect, useState, type FormEvent } from 'react'
import { getApiErrorMessage } from '../api/client'
import { eventsApi } from '../api/resources'
import { AdminEventRow } from '../components/AdminEventRow'
import { EmptyState } from '../components/EmptyState'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import type { Event, EventCreate, EventStatus } from '../types/api'

interface EventFormState {
  event_code: string
  name: string
  venue_name: string
  venue_address: string
  category: string
  description: string
  starts_at: string
  ends_at: string
  ticket_price: string
  total_seats: string
  status: EventStatus
}

const initialForm: EventFormState = {
  event_code: '',
  name: '',
  venue_name: '',
  venue_address: '',
  category: '',
  description: '',
  starts_at: '',
  ends_at: '',
  ticket_price: '',
  total_seats: '',
  status: 'PUBLISHED',
}

export function AdminDashboardPage() {
  const [events, setEvents] = useState<Event[]>([])
  const [form, setForm] = useState<EventFormState>(initialForm)
  const [isLoading, setIsLoading] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  async function loadEvents() {
    try {
      setEvents(await eventsApi.list())
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Could not load events.'))
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    eventsApi
      .list()
      .then((result) => {
        if (active) setEvents(result)
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Could not load events.'))
        }
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  function refreshEvents() {
    setIsLoading(true)
    setError(null)
    void loadEvents()
  }

  function updateField<Key extends keyof EventFormState>(
    key: Key,
    value: EventFormState[Key],
  ) {
    setForm((current) => ({ ...current, [key]: value }))
  }

  async function createEvent(submitEvent: FormEvent<HTMLFormElement>) {
    submitEvent.preventDefault()
    setError(null)
    setNotice(null)
    setIsSubmitting(true)
    try {
      const payload: EventCreate = {
        event_code: form.event_code.trim(),
        name: form.name.trim(),
        venue_name: form.venue_name.trim(),
        venue_address: form.venue_address.trim() || null,
        category: form.category.trim() || null,
        description: form.description.trim() || null,
        starts_at: new Date(form.starts_at).toISOString(),
        ends_at: new Date(form.ends_at).toISOString(),
        ticket_price: form.ticket_price,
        total_seats: Number(form.total_seats),
        status: form.status,
      }
      await eventsApi.create(payload)
      setForm(initialForm)
      setNotice('Event created.')
      await loadEvents()
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Could not create this event.'))
    } finally {
      setIsSubmitting(false)
    }
  }

  function updateEvent(updatedEvent: Event) {
    setEvents((current) =>
      current.map((event) => (event.id === updatedEvent.id ? updatedEvent : event)),
    )
    setNotice('Event updated.')
  }

  function removeEvent(eventId: string) {
    setEvents((current) => current.filter((event) => event.id !== eventId))
    setNotice('Event deleted.')
  }

  return (
    <div className="page-shell py-10 sm:py-14">
      <p className="eyebrow">Event management</p>
      <h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-950">
        Admin dashboard
      </h1>
      <p className="mt-2 text-sm text-slate-600">
        Create and manage upcoming events and their seat capacity.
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
          <ErrorMessage message={error} onRetry={refreshEvents} />
        </div>
      )}

      <section
        aria-labelledby="create-event-heading"
        className="mt-8 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7"
      >
        <h2
          className="text-xl font-semibold text-slate-950"
          id="create-event-heading"
        >
          Create an event
        </h2>
        <form className="mt-5 grid gap-4 sm:grid-cols-2" onSubmit={createEvent}>
          <Field
            id="event-code"
            label="Event code"
            onChange={(value) => updateField('event_code', value)}
            required
            value={form.event_code}
          />
          <Field
            id="event-name"
            label="Event name"
            onChange={(value) => updateField('name', value)}
            required
            value={form.name}
          />
          <Field
            id="venue-name"
            label="Venue"
            onChange={(value) => updateField('venue_name', value)}
            required
            value={form.venue_name}
          />
          <Field
            id="venue-address"
            label="Venue address (optional)"
            onChange={(value) => updateField('venue_address', value)}
            value={form.venue_address}
          />
          <Field
            id="event-category"
            label="Category (optional)"
            onChange={(value) => updateField('category', value)}
            value={form.category}
          />
          <Field
            id="ticket-price"
            label="Ticket price"
            min="0.01"
            onChange={(value) => updateField('ticket_price', value)}
            required
            step="0.01"
            type="number"
            value={form.ticket_price}
          />
          <Field
            id="event-start"
            label="Starts at"
            onChange={(value) => updateField('starts_at', value)}
            required
            type="datetime-local"
            value={form.starts_at}
          />
          <Field
            id="event-end"
            label="Ends at"
            onChange={(value) => updateField('ends_at', value)}
            required
            type="datetime-local"
            value={form.ends_at}
          />
          <Field
            id="event-seats"
            label="Total seats"
            min="1"
            onChange={(value) => updateField('total_seats', value)}
            required
            type="number"
            value={form.total_seats}
          />
          <div>
            <label className="field-label" htmlFor="event-status">
              Visibility
            </label>
            <select
              className="field-input"
              id="event-status"
              onChange={(changeEvent) =>
                updateField('status', changeEvent.target.value as EventStatus)
              }
              value={form.status}
            >
              <option value="PUBLISHED">Published</option>
              <option value="DRAFT">Draft</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="field-label" htmlFor="event-description">
              Description (optional)
            </label>
            <textarea
              className="field-input min-h-24"
              id="event-description"
              onChange={(changeEvent) =>
                updateField('description', changeEvent.target.value)
              }
              value={form.description}
            />
          </div>
          <div className="sm:col-span-2">
            <button
              className="button button-primary"
              disabled={isSubmitting}
              type="submit"
            >
              {isSubmitting ? 'Creating event…' : 'Create event'}
            </button>
          </div>
        </form>
      </section>

      <section aria-labelledby="managed-events-heading" className="mt-10">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2
              className="text-xl font-semibold text-slate-950"
              id="managed-events-heading"
            >
              Upcoming events
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Events with booking history cannot be deleted.
            </p>
          </div>
          <button
            className="button button-secondary"
            onClick={refreshEvents}
            type="button"
          >
            Refresh
          </button>
        </div>
        {isLoading ? (
          <Loading label="Loading managed events" />
        ) : !error && events.length === 0 ? (
          <div className="mt-5">
            <EmptyState title="No upcoming events">
              Events you create will appear here.
            </EmptyState>
          </div>
        ) : (
          <div className="mt-5 space-y-4">
            {events.map((event) => (
              <AdminEventRow
                event={event}
                key={event.id}
                onDeleted={removeEvent}
                onUpdated={updateEvent}
              />
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

function Field({
  id,
  label,
  value,
  onChange,
  required = false,
  type = 'text',
  min,
  step,
}: {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
  required?: boolean
  type?: string
  min?: string
  step?: string
}) {
  return (
    <div>
      <label className="field-label" htmlFor={id}>
        {label}
      </label>
      <input
        className="field-input"
        id={id}
        min={min}
        onChange={(event) => onChange(event.target.value)}
        required={required}
        step={step}
        type={type}
        value={value}
      />
    </div>
  )
}
