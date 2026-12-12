import { useEffect, useState, type FormEvent } from 'react'
import { eventsApi } from '../api/resources'
import { getApiErrorMessage } from '../api/client'
import { EmptyState } from '../components/EmptyState'
import { ErrorMessage } from '../components/ErrorMessage'
import { EventCard } from '../components/EventCard'
import { Loading } from '../components/Loading'
import type { Event } from '../types/api'

export function EventsPage() {
  const [events, setEvents] = useState<Event[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [name, setName] = useState('')
  const [venue, setVenue] = useState('')
  const [category, setCategory] = useState('')
  const [date, setDate] = useState('')
  const [minPrice, setMinPrice] = useState('')
  const [maxPrice, setMaxPrice] = useState('')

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

  function retryEvents() {
    setIsLoading(true)
    setError(null)
    void loadEvents()
  }

  async function searchEvents(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsLoading(true)
    setError(null)
    try {
      const filters = {
        ...(name.trim() ? { name: name.trim() } : {}),
        ...(venue.trim() ? { venue: venue.trim() } : {}),
        ...(category.trim() ? { category: category.trim() } : {}),
        ...(date ? { date } : {}),
        ...(minPrice ? { min_price: minPrice } : {}),
        ...(maxPrice ? { max_price: maxPrice } : {}),
      }
      setEvents(
        Object.keys(filters).length
          ? await eventsApi.search(filters)
          : await eventsApi.list(),
      )
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Could not search events.'))
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="page-shell py-10 sm:py-14">
      <section className="relative overflow-hidden rounded-3xl bg-emerald-950 px-6 py-10 text-white sm:px-10 sm:py-14">
        <div aria-hidden="true" className="absolute -right-10 -top-20 size-72 rounded-full border-[48px] border-white/5" />
        <div className="relative max-w-2xl">
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-lime-300">
            Find your people
          </p>
          <h1 className="mt-4 text-4xl font-semibold tracking-tight sm:text-5xl">
            Good things happen when we gather.
          </h1>
          <p className="mt-4 max-w-xl leading-7 text-emerald-100">
            Explore upcoming events, find a date that works, and reserve your
            place.
          </p>
        </div>
      </section>

      <section aria-labelledby="events-heading" className="mt-10">
        <div className="flex flex-col gap-5 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="eyebrow">The calendar</p>
            <h2
              className="mt-1 text-2xl font-semibold tracking-tight text-slate-950"
              id="events-heading"
            >
              Upcoming events
            </h2>
          </div>
          <form
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3"
            onSubmit={searchEvents}
            role="search"
          >
            <label className="sr-only" htmlFor="event-name-filter">
              Search event names
            </label>
            <input
              className="field-input min-w-0"
              id="event-name-filter"
              onChange={(event) => setName(event.target.value)}
              placeholder="Event name"
              value={name}
            />
            <label className="sr-only" htmlFor="event-category-filter">
              Filter by category
            </label>
            <input
              className="field-input min-w-0"
              id="event-category-filter"
              onChange={(event) => setCategory(event.target.value)}
              placeholder="Category"
              value={category}
            />
            <label className="sr-only" htmlFor="event-venue-filter">
              Filter by venue
            </label>
            <input
              className="field-input min-w-0"
              id="event-venue-filter"
              onChange={(event) => setVenue(event.target.value)}
              placeholder="Venue"
              value={venue}
            />
            <label className="sr-only" htmlFor="event-date-filter">
              Filter by date
            </label>
            <input
              className="field-input min-w-0"
              id="event-date-filter"
              onChange={(event) => setDate(event.target.value)}
              type="date"
              value={date}
            />
            <label className="sr-only" htmlFor="min-price-filter">
              Minimum price
            </label>
            <input
              className="field-input min-w-0"
              id="min-price-filter"
              min="0.01"
              onChange={(event) => setMinPrice(event.target.value)}
              placeholder="Min price"
              step="0.01"
              type="number"
              value={minPrice}
            />
            <label className="sr-only" htmlFor="max-price-filter">
              Maximum price
            </label>
            <input
              className="field-input min-w-0"
              id="max-price-filter"
              min="0.01"
              onChange={(event) => setMaxPrice(event.target.value)}
              placeholder="Max price"
              step="0.01"
              type="number"
              value={maxPrice}
            />
            <button className="button button-primary justify-center" type="submit">
              Search
            </button>
          </form>
        </div>

        {error && (
          <div className="mt-6">
            <ErrorMessage message={error} onRetry={retryEvents} />
          </div>
        )}
        {isLoading ? (
          <Loading label="Loading upcoming events" />
        ) : !error && events.length === 0 ? (
          <div className="mt-6">
            <EmptyState title="No events found">
              Try different search terms, or check back as new events are added.
            </EmptyState>
          </div>
        ) : (
          <div className="mt-6 grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
            {events.map((event) => (
              <EventCard event={event} key={event.id} />
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
