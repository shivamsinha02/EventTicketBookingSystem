import { AxiosError, type AxiosAdapter } from 'axios'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  api,
  AUTH_SESSION_EXPIRED_EVENT,
  getApiErrorMessage,
} from './client'

const originalAdapter = api.defaults.adapter

describe('API client', () => {
  beforeEach(() => {
    window.sessionStorage.clear()
  })

  afterEach(() => {
    api.defaults.adapter = originalAdapter
    window.sessionStorage.clear()
  })

  it('attaches the stored access token to requests', async () => {
    window.sessionStorage.setItem('access_token', 'test-access-token')
    let authorizationHeader: unknown

    await api.get('/health', {
      adapter: async (config) => {
        authorizationHeader = config.headers.get('Authorization')
        return {
          config,
          data: { status: 'ok' },
          headers: {},
          status: 200,
          statusText: 'OK',
        }
      },
    })

    expect(authorizationHeader).toBe('Bearer test-access-token')
  })

  it('clears an expired token and signals the authentication context', async () => {
    window.sessionStorage.setItem('access_token', 'expired-token')
    const onExpired = vi.fn()
    window.addEventListener(AUTH_SESSION_EXPIRED_EVENT, onExpired, { once: true })
    const unauthorizedAdapter: AxiosAdapter = async (config) => {
      throw new AxiosError(
        'Unauthorized',
        AxiosError.ERR_BAD_REQUEST,
        config,
        undefined,
        {
          config,
          data: { detail: 'Invalid or expired access token.' },
          headers: {},
          status: 401,
          statusText: 'Unauthorized',
        },
      )
    }

    await expect(
      api.get('/auth/me', { adapter: unauthorizedAdapter }),
    ).rejects.toMatchObject({ response: { status: 401 } })

    expect(window.sessionStorage.getItem('access_token')).toBeNull()
    expect(onExpired).toHaveBeenCalledOnce()
  })

  it('converts backend detail and validation responses into readable messages', async () => {
    const conflict = await requestFailure(409, {
      detail: 'Event has existing bookings.',
    })
    const validation = await requestFailure(422, {
      detail: [
        { loc: ['body', 'tickets'], msg: 'Input should be greater than 0' },
        { loc: ['body', 'event_id'], msg: 'Field required' },
      ],
    })
    expect(getApiErrorMessage(conflict)).toBe('Event has existing bookings.')
    expect(getApiErrorMessage(validation)).toBe(
      'Input should be greater than 0 Field required',
    )
  })
})

async function requestFailure(status: number, data: unknown): Promise<unknown> {
  const failingAdapter: AxiosAdapter = async (config) => {
    throw new AxiosError(
      'Request failed',
      AxiosError.ERR_BAD_REQUEST,
      config,
      undefined,
      {
        config,
        data,
        headers: {},
        status,
        statusText: 'Request failed',
      },
    )
  }

  try {
    await api.get('/test', { adapter: failingAdapter })
  } catch (error) {
    return error
  }
  throw new Error('Expected request to fail')
}
