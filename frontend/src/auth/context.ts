import { createContext } from 'react'
import type { User } from '../types/api'

export interface AuthContextValue {
  user: User | null
  isLoading: boolean
  sessionMessage: string | null
  login: (email: string, password: string) => Promise<void>
  register: (email: string, password: string) => Promise<void>
  logout: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
