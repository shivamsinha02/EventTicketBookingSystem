import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { getApiErrorMessage } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { ErrorMessage } from '../components/ErrorMessage'

export function RegisterPage() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setIsSubmitting(true)
    try {
      await register(email, password)
      navigate('/login', {
        replace: true,
        state: { notice: 'Account created. Sign in to continue.' },
      })
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Account registration failed.'))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <section className="mx-auto grid min-h-[65vh] w-full max-w-5xl items-center gap-10 py-12 lg:grid-cols-[0.85fr_1fr]">
      <div className="w-full max-w-md justify-self-center">
        <p className="eyebrow">Your next night out starts here</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          Create your account
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          An account is required to book and manage event tickets.
        </p>
        {error && <div className="mt-5"><ErrorMessage message={error} /></div>}

        <form className="mt-7 space-y-5" onSubmit={handleSubmit}>
          <div>
            <label className="field-label" htmlFor="register-email">
              Email address
            </label>
            <input
              autoComplete="email"
              className="field-input"
              id="register-email"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </div>
          <div>
            <label className="field-label" htmlFor="register-password">
              Password
            </label>
            <input
              autoComplete="new-password"
              className="field-input"
              id="register-password"
              minLength={8}
              onChange={(event) => setPassword(event.target.value)}
              required
              type="password"
              value={password}
            />
            <p className="mt-2 text-xs text-slate-500">
              Use at least 8 characters.
            </p>
          </div>
          <button
            className="button button-primary w-full justify-center"
            disabled={isSubmitting}
            type="submit"
          >
            {isSubmitting ? 'Creating account…' : 'Create account'}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          Already registered?{' '}
          <Link className="font-semibold text-emerald-800 underline" to="/login">
            Sign in
          </Link>
        </p>
      </div>

      <div className="hidden overflow-hidden rounded-3xl bg-lime-100 p-10 lg:block">
        <div className="grid aspect-square max-h-80 place-items-center rounded-full bg-emerald-800 text-center text-white">
          <div className="max-w-xs px-8">
            <p className="text-sm font-semibold uppercase tracking-[0.2em] text-lime-200">
              Gather together
            </p>
            <p className="mt-4 text-4xl font-semibold leading-tight">
              Live moments beat saved tabs.
            </p>
          </div>
        </div>
        <p className="mt-8 text-center text-sm leading-6 text-emerald-950">
          Create an account to see upcoming events and keep your bookings
          organized.
        </p>
      </div>
    </section>
  )
}
