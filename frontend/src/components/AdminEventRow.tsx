import { useState, type FormEvent } from 'react'
import { getApiErrorMessage } from '../api/client'
import { eventsApi } from '../api/resources'
import { ErrorMessage } from './ErrorMessage'
import type { Event, EventCreate, EventStatus } from '../types/api'

interface EditableEvent {
  name: string
  description: string
  venue_name: string
  venue_address: string
  category: string
  starts_at: string
  ends_at: string
  ticket_price: string
  total_seats: string
  status: EventStatus
}

function toLocalDateTime(value: string) {
  const date = new Date(value)
  const localDate = new Date(
    date.getTime() - date.getTimezoneOffset() * 60_000,
  )
  return localDate.toISOString().slice(0, 16)
}

function toEditableEvent(event: Event): EditableEvent {
  return {
    name: event.name,
    description: event.description ?? '',
    venue_name: event.venue_name,
    venue_address: event.venue_address ?? '',
    category: event.category ?? '',
    starts_at: toLocalDateTime(event.starts_at),
    ends_at: toLocalDateTime(event.ends_at),
    ticket_price: event.ticket_price,
    total_seats: String(event.total_seats),
    status: event.status,
  }
}

export function AdminEventRow({
  event,
  onUpdated,
  onDeleted,
}: {
  event: Event
  onUpdated: (event: Event) => void
  onDeleted: (eventId: string) => void
}) {
  const [details, setDetails] = useState(() => toEditableEvent(event))
  const [additionalSeats, setAdditionalSeats] = useState('1')
  const [error, setError] = useState<string | null>(null)
  const [isEditing, setIsEditing] = useState(false)
  const [isWorking, setIsWorking] = useState(false)

  function updateField<Key extends keyof EditableEvent>(
    key: Key,
    value: EditableEvent[Key],
  ) {
    setDetails((current) => ({ ...current, [key]: value }))
  }

  function acceptUpdatedEvent(updatedEvent: Event) {
    setDetails(toEditableEvent(updatedEvent))
    onUpdated(updatedEvent)
  }

  async function saveEvent(submitEvent: FormEvent<HTMLFormElement>) {
    submitEvent.preventDefault()
    setError(null)
    setIsWorking(true)
    try {
      const changes: Partial<EventCreate> = {
        name: details.name.trim(),
        description: details.description.trim() || null,
        venue_name: details.venue_name.trim(),
        venue_address: details.venue_address.trim() || null,
        category: details.category.trim() || null,
        starts_at: new Date(details.starts_at).toISOString(),
        ends_at: new Date(details.ends_at).toISOString(),
        ticket_price: details.ticket_price,
        total_seats: Number(details.total_seats),
        status: details.status,
      }
      acceptUpdatedEvent(await eventsApi.update(event.id, changes))
      setIsEditing(false)
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Could not update this event.'))
    } finally {
      setIsWorking(false)
    }
  }

  async function addSeats(submitEvent: FormEvent<HTMLFormElement>) {
    submitEvent.preventDefault()
    setError(null)
    setIsWorking(true)
    try {
      acceptUpdatedEvent(
        await eventsApi.addSeats(event.id, Number(additionalSeats)),
      )
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Could not add seats.'))
    } finally {
      setIsWorking(false)
    }
  }

  async function deleteEvent() {
    if (!window.confirm(`Delete “${event.name}”? This cannot be undone.`)) return
    setError(null)
    setIsWorking(true)
    try {
      await eventsApi.delete(event.id)
      onDeleted(event.id)
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Could not delete this event.'))
    } finally {
      setIsWorking(false)
    }
  }

  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-emerald-800">
            {event.event_code} · {event.status}
          </p>
          <p className="mt-1 text-sm text-slate-600">
            {event.venue_name} · {new Date(event.starts_at).toLocaleString()}
          </p>
          <p className="mt-1 text-sm text-slate-600">
            {event.remaining_seats} remaining of {event.total_seats}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            aria-expanded={isEditing}
            className="button button-secondary"
            disabled={isWorking}
            onClick={() => setIsEditing((editing) => !editing)}
            type="button"
          >
            {isEditing ? 'Close editor' : 'Edit details'}
          </button>
          <button
            className="button button-danger"
            disabled={isWorking}
            onClick={() => void deleteEvent()}
            type="button"
          >
            Delete
          </button>
        </div>
      </div>

      {error && (
        <div className="mt-4">
          <ErrorMessage message={error} />
        </div>
      )}

      {isEditing && (
        <form
          className="mt-5 grid gap-4 border-t border-slate-100 pt-5 sm:grid-cols-2"
          onSubmit={(submitEvent) => void saveEvent(submitEvent)}
        >
          <EditableField
            id={`name-${event.id}`}
            label="Event name"
            onChange={(value) => updateField('name', value)}
            required
            value={details.name}
          />
          <EditableField
            id={`venue-${event.id}`}
            label="Venue"
            onChange={(value) => updateField('venue_name', value)}
            required
            value={details.venue_name}
          />
          <EditableField
            id={`venue-address-${event.id}`}
            label="Venue address"
            onChange={(value) => updateField('venue_address', value)}
            value={details.venue_address}
          />
          <EditableField
            id={`category-${event.id}`}
            label="Category"
            onChange={(value) => updateField('category', value)}
            value={details.category}
          />
          <EditableField
            id={`starts-at-${event.id}`}
            label="Starts at"
            onChange={(value) => updateField('starts_at', value)}
            required
            type="datetime-local"
            value={details.starts_at}
          />
          <EditableField
            id={`ends-at-${event.id}`}
            label="Ends at"
            onChange={(value) => updateField('ends_at', value)}
            required
            type="datetime-local"
            value={details.ends_at}
          />
          <EditableField
            id={`price-${event.id}`}
            label="Ticket price"
            min="0.01"
            onChange={(value) => updateField('ticket_price', value)}
            required
            step="0.01"
            type="number"
            value={details.ticket_price}
          />
          <EditableField
            id={`capacity-${event.id}`}
            label="Total capacity"
            min="1"
            onChange={(value) => updateField('total_seats', value)}
            required
            step="1"
            type="number"
            value={details.total_seats}
          />
          <div>
            <label className="field-label" htmlFor={`status-${event.id}`}>
              Visibility
            </label>
            <select
              className="field-input"
              id={`status-${event.id}`}
              onChange={(changeEvent) =>
                updateField('status', changeEvent.target.value as EventStatus)
              }
              value={details.status}
            >
              <option value="PUBLISHED">Published</option>
              <option value="DRAFT">Draft</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label
              className="field-label"
              htmlFor={`description-${event.id}`}
            >
              Description
            </label>
            <textarea
              className="field-input min-h-20"
              id={`description-${event.id}`}
              onChange={(changeEvent) =>
                updateField('description', changeEvent.target.value)
              }
              value={details.description}
            />
          </div>
          <div className="flex flex-wrap gap-2 sm:col-span-2">
            <button
              className="button button-primary"
              disabled={isWorking}
              type="submit"
            >
              {isWorking ? 'Saving…' : 'Save event'}
            </button>
            <button
              className="button button-secondary"
              disabled={isWorking}
              onClick={() => {
                setDetails(toEditableEvent(event))
                setIsEditing(false)
              }}
              type="button"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      <form
        className="mt-5 flex flex-col gap-2 border-t border-slate-100 pt-5 sm:flex-row"
        onSubmit={(submitEvent) => void addSeats(submitEvent)}
      >
        <EditableField
          id={`additional-seats-${event.id}`}
          label="Additional seats"
          min="1"
          onChange={setAdditionalSeats}
          required
          step="1"
          type="number"
          value={additionalSeats}
        />
        <button
          className="button button-secondary shrink-0 self-end"
          disabled={isWorking || Number(additionalSeats) < 1}
          type="submit"
        >
          Add seats
        </button>
      </form>
    </article>
  )
}

function EditableField({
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
        onChange={(inputEvent) => onChange(inputEvent.target.value)}
        required={required}
        step={step}
        type={type}
        value={value}
      />
    </div>
  )
}
