import { useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `rounded-lg px-3 py-2 text-sm font-medium transition ${
    isActive
      ? 'bg-emerald-50 text-emerald-800'
      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
  }`

export function Navbar() {
  const { user, logout } = useAuth()
  const [menuOpen, setMenuOpen] = useState(false)
  const navigate = useNavigate()

  function signOut() {
    logout()
    setMenuOpen(false)
    navigate('/events')
  }

  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="page-shell flex min-h-16 items-center justify-between gap-4">
        <Link
          className="flex items-center gap-2 font-bold tracking-tight text-slate-950"
          to="/events"
          onClick={() => setMenuOpen(false)}
        >
          <span
            aria-hidden="true"
            className="grid size-9 place-items-center rounded-xl bg-emerald-700 text-sm text-white"
          >
            G
          </span>
          Gather
        </Link>

        <button
          aria-controls="primary-navigation"
          aria-expanded={menuOpen}
          aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
          className="button button-secondary px-3 md:hidden"
          onClick={() => setMenuOpen((open) => !open)}
          type="button"
        >
          <span aria-hidden="true">{menuOpen ? 'Close' : 'Menu'}</span>
        </button>

        <nav
          aria-label="Primary navigation"
          className={`${menuOpen ? 'absolute inset-x-0 top-full flex flex-col border-b border-slate-200 bg-white p-4 shadow-lg md:static md:flex-row md:border-0 md:bg-transparent md:p-0 md:shadow-none' : 'hidden md:flex'} items-stretch gap-1 md:items-center`}
          id="primary-navigation"
        >
          <NavLink
            className={linkClass}
            onClick={() => setMenuOpen(false)}
            to="/events"
          >
            Events
          </NavLink>
          {user && (
            <NavLink
              className={linkClass}
              onClick={() => setMenuOpen(false)}
              to="/bookings"
            >
              My bookings
            </NavLink>
          )}
          {user?.role === 'ADMIN' && (
            <NavLink
              className={linkClass}
              onClick={() => setMenuOpen(false)}
              to="/admin"
            >
              Admin dashboard
            </NavLink>
          )}
          <div className="mt-2 flex flex-col gap-2 border-t border-slate-200 pt-3 md:ml-3 md:mt-0 md:flex-row md:items-center md:border-0 md:pt-0">
            {user ? (
              <>
                <span className="px-3 text-xs text-slate-500">
                  {user.email}
                </span>
                <button
                  className="button button-secondary"
                  onClick={signOut}
                  type="button"
                >
                  Sign out
                </button>
              </>
            ) : (
              <>
                <NavLink
                  className={linkClass}
                  onClick={() => setMenuOpen(false)}
                  to="/login"
                >
                  Sign in
                </NavLink>
                <Link
                  className="button button-primary"
                  onClick={() => setMenuOpen(false)}
                  to="/register"
                >
                  Create account
                </Link>
              </>
            )}
          </div>
        </nav>
      </div>
    </header>
  )
}
