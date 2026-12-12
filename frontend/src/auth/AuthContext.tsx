import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { AUTH_SESSION_EXPIRED_EVENT } from '../api/client'
import { authApi } from '../api/resources'
import { AuthContext } from './context'
import type { User } from '../types/api'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [sessionMessage, setSessionMessage] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(() =>
    Boolean(window.sessionStorage.getItem('access_token')),
  )

  const expireSession = useCallback(() => {
    window.sessionStorage.removeItem('access_token')
    setUser(null)
    setSessionMessage('Your session expired. Please sign in again.')
  }, [])

  useEffect(() => {
    let active = true
    window.addEventListener(AUTH_SESSION_EXPIRED_EVENT, expireSession)
    const token = window.sessionStorage.getItem('access_token')

    if (!token) {
      return () => {
        active = false
        window.removeEventListener(AUTH_SESSION_EXPIRED_EVENT, expireSession)
      }
    }

    authApi
      .currentUser()
      .then((currentUser) => {
        if (active) setUser(currentUser)
      })
      .catch(() => {
        if (active) {
          if (window.sessionStorage.getItem('access_token')) {
            setSessionMessage(
              'Could not verify your session. Please sign in to continue.',
            )
          }
        }
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })

    return () => {
      active = false
      window.removeEventListener(AUTH_SESSION_EXPIRED_EVENT, expireSession)
    }
  }, [expireSession])

  async function login(email: string, password: string) {
    setSessionMessage(null)
    const token = await authApi.login(email, password)
    window.sessionStorage.setItem('access_token', token.access_token)
    try {
      setUser(await authApi.currentUser())
    } catch (error) {
      setUser(null)
      if (!window.sessionStorage.getItem('access_token')) {
        setSessionMessage('Your session expired. Please sign in again.')
      }
      throw error
    }
  }

  async function register(email: string, password: string) {
    await authApi.register(email, password)
  }

  function logout() {
    window.sessionStorage.removeItem('access_token')
    setUser(null)
    setSessionMessage(null)
  }

  const value = useMemo(
    () => ({ user, isLoading, sessionMessage, login, register, logout }),
    [user, isLoading, sessionMessage],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
