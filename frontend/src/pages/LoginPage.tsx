import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { getApiErrorMessage } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { ErrorMessage } from '../components/ErrorMessage'

interface LoginLocationState {
  from?: {
    pathname?: string
  }
  notice?: string
}

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const locationState = location.state as LoginLocationState | null
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setIsSubmitting(true)
    try {
      await login(email, password)
      navigate(locationState?.from?.pathname || '/events', { replace: true })
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Sign in failed. Check your credentials.'))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <section className="mx-auto grid min-h-[65vh] w-full max-w-5xl items-center gap-10 py-12 lg:grid-cols-[1fr_0.85fr]">
      <div className="hidden rounded-3xl bg-emerald-950 p-10 text-white lg:block">
        <p className="text-sm font-semibold uppercase tracking-[0.2em] text-lime-300">
          Make room for a good night
        </p>
        <h1 className="mt-5 text-4xl font-semibold leading-tight">
          Find your next reason to get together.
        </h1>
        <p className="mt-5 max-w-md leading-7 text-emerald-100">
          Sign in to explore upcoming events, reserve your tickets, and keep
          your bookings in one place.
        </p>
      </div>

      <div className="w-full max-w-md justify-self-center">
        <p className="eyebrow">Welcome back</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          Sign in to Gather
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Use the account email and password you registered with.
        </p>
        {locationState?.notice && (
          <p
            className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900"
            role="status"
          >
            {locationState.notice}
          </p>
        )}
        {error && <div className="mt-5"><ErrorMessage message={error} /></div>}

        <form className="mt-7 space-y-5" onSubmit={handleSubmit}>
          <div>
            <label className="field-label" htmlFor="login-email">
              Email address
            </label>
            <input
              autoComplete="email"
              className="field-input"
              id="login-email"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </div>
          <div>
            <label className="field-label" htmlFor="login-password">
              Password
            </label>
            <input
              autoComplete="current-password"
              className="field-input"
              id="login-password"
              onChange={(event) => setPassword(event.target.value)}
              required
              type="password"
              value={password}
            />
          </div>
          <button
            className="button button-primary w-full justify-center"
            disabled={isSubmitting}
            type="submit"
          >
            {isSubmitting ? 'Signing in…' : 'Sign in'}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          New to Gather?{' '}
          <Link className="font-semibold text-emerald-800 underline" to="/register">
            Create an account
          </Link>
        </p>
      </div>
    </section>
  )
}
