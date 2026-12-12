import { Link } from 'react-router-dom'

export function NotFoundPage() {
  return (
    <div className="page-shell grid min-h-[55vh] place-items-center py-16">
      <section className="max-w-lg text-center">
        <p className="eyebrow">404 · Page not found</p>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950">
          This page isn’t on the calendar.
        </h1>
        <p className="mt-3 text-slate-600">
          The address may be incorrect, or the page may have moved.
        </p>
        <Link className="button button-primary mt-6" to="/events">
          Browse events
        </Link>
      </section>
    </div>
  )
}
