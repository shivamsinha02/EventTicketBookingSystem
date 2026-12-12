import { Link } from 'react-router-dom'
import type { Event } from '../types/api'

const dateFormatter = new Intl.DateTimeFormat(undefined, {
  dateStyle: 'medium',
  timeStyle: 'short',
})

const priceFormatter = new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

export function EventCard({ event }: { event: Event }) {
  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
      <div
        aria-hidden="true"
        className="relative flex h-36 items-end overflow-hidden bg-gradient-to-br from-emerald-900 via-emerald-700 to-lime-500 p-5"
      >
        <span className="absolute -right-4 -top-8 size-36 rounded-full border-[24px] border-white/10" />
        <span className="absolute right-10 top-8 size-14 rounded-full bg-lime-200/20 blur-sm" />
        <span className="relative rounded-full bg-white/15 px-3 py-1 text-xs font-semibold uppercase tracking-widest text-white">
          {event.category || 'Gathering'}
        </span>
      </div>
      <div className="flex flex-1 flex-col p-5">
        <p className="text-sm font-semibold text-emerald-800">
          {dateFormatter.format(new Date(event.starts_at))}
        </p>
        <h2 className="mt-2 text-xl font-semibold tracking-tight text-slate-950">
          {event.name}
        </h2>
        <p className="mt-1 text-sm text-slate-600">{event.venue_name}</p>
        {event.description && (
          <p className="mt-3 line-clamp-2 text-sm leading-6 text-slate-600">
            {event.description}
          </p>
        )}
        <div className="mt-auto flex items-end justify-between gap-4 pt-6">
          <div>
            <p className="text-lg font-bold text-slate-950">
              {priceFormatter.format(Number(event.ticket_price))}
            </p>
            <p className="text-xs text-slate-500">per ticket</p>
            <p className="text-xs text-slate-500">
              {event.remaining_seats} seats left
            </p>
          </div>
          <Link className="button button-secondary" to={`/events/${event.id}`}>
            View event
          </Link>
        </div>
      </div>
    </article>
  )
}
