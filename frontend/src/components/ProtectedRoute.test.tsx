import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ProtectedRoute } from './ProtectedRoute'

const authState = vi.hoisted(() => ({
  user: null as null | { id: string; role: 'CUSTOMER' | 'ADMIN' },
  isLoading: false,
}))

vi.mock('../auth/useAuth', () => ({
  useAuth: () => authState,
}))

function renderProtectedRoute(roles?: Array<'CUSTOMER' | 'ADMIN'>) {
  return render(
    <MemoryRouter initialEntries={['/private']}>
      <Routes>
        <Route path="/login" element={<p>Sign in page</p>} />
        <Route path="/events" element={<p>Events page</p>} />
        <Route element={<ProtectedRoute roles={roles} />}>
          <Route path="/private" element={<p>Protected content</p>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe('ProtectedRoute', () => {
  beforeEach(() => {
    authState.user = null
    authState.isLoading = false
  })

  it('redirects unauthenticated visitors to sign in', () => {
    renderProtectedRoute()
    expect(screen.getByText('Sign in page')).toBeInTheDocument()
  })

  it('redirects authenticated users without the required role', () => {
    authState.user = { id: 'user-id', role: 'CUSTOMER' }
    renderProtectedRoute(['ADMIN'])
    expect(screen.getByText('Events page')).toBeInTheDocument()
  })

  it('renders the protected content for an authorized user', () => {
    authState.user = { id: 'admin-id', role: 'ADMIN' }
    renderProtectedRoute(['ADMIN'])
    expect(screen.getByText('Protected content')).toBeInTheDocument()
  })
})
