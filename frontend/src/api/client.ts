import axios, { type AxiosError } from 'axios'

export const AUTH_SESSION_EXPIRED_EVENT = 'auth-session-expired'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use((config) => {
  const token = window.sessionStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 401 &&
      window.sessionStorage.getItem('access_token')
    ) {
      window.sessionStorage.removeItem('access_token')
      window.dispatchEvent(new Event(AUTH_SESSION_EXPIRED_EVENT))
    }
    return Promise.reject(error)
  },
)

export function getApiErrorMessage(
  error: unknown,
  fallback = 'The request could not be completed. Please try again.',
): string {
  if (!axios.isAxiosError(error)) {
    return fallback
  }

  const data = (error as AxiosError<{ detail?: unknown }>).response?.data
  if (typeof data?.detail === 'string') {
    return data.detail
  }
  if (Array.isArray(data?.detail)) {
    const messages = data.detail
      .map((item) =>
        typeof item === 'object' && item !== null && 'msg' in item
          ? String(item.msg)
          : null,
      )
      .filter((message): message is string => message !== null)
    if (messages.length > 0) {
      return messages.join(' ')
    }
  }

  return fallback
}
