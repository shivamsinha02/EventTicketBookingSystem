import {
  type AxiosAdapter,
  type InternalAxiosRequestConfig,
} from 'axios'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { api } from './client'
import { authApi, bookingsApi, eventsApi } from './resources'

const originalAdapter = api.defaults.adapter
const requests: InternalAxiosRequestConfig[] = []
let responseBody: unknown

const userResponse = {
  id: '90b8ef51-9979-4c7f-9ab1-15145085d6ad',
  email: 'customer@example.test',
  role: 'CUSTOMER',
  is_active: true,
  created_at: '2026-12-12T10:00:00Z',
  updated_at: '2026-12-12T10:00:00Z',
}

const eventResponse = {
  id: 'b6db7998-8ee8-44c9-872c-e9c4a0da83d0',
  event_code: 'LIVE-001',
  name: 'Live concert',
  description: null,
  venue_name: 'Town Hall',
  venue_address: null,
  category: 'Music',
  starts_at: '2026-12-20T19:00:00Z',
  ends_at: '2026-12-20T22:00:00Z',
  ticket_price: '25.00',
  total_seats: 80,
  remaining_seats: 80,
  status: 'PUBLISHED',
  created_at: '2026-12-12T10:00:00Z',
  updated_at: '2026-12-12T10:00:00Z',
}

const bookingResponse = {
  id: '35bc1f1f-e4bd-4faa-98e6-74e9ee9cf6ed',
  user_id: userResponse.id,
  event_id: eventResponse.id,
  tickets: 2,
  unit_price: '25.00',
  total_price: '50.00',
  status: 'CONFIRMED',
  booked_at: '2026-12-12T10:00:00Z',
  cancelled_at: null,
}

const contractAdapter: AxiosAdapter = async (config) => {
  requests.push(config)
  return {
    config,
    data: responseBody,
    headers: {},
    status: 200,
    statusText: 'OK',
  }
}

describe('backend API resource contracts', () => {
  beforeEach(() => {
    requests.length = 0
    responseBody = {}
    api.defaults.adapter = contractAdapter
  })

  afterEach(() => {
    api.defaults.adapter = originalAdapter
  })

  it('uses the registration and login request and response schemas', async () => {
    responseBody = userResponse
    expect(await authApi.register('customer@example.test', 'strong-pass-1')).toEqual(
      userResponse,
    )
    expect(requests[0].url).toBe('/auth/register')
    expect(requests[0].method).toBe('post')
    expect(readBody(requests[0])).toEqual({
      email: 'customer@example.test',
      password: 'strong-pass-1',
    })

    responseBody = { access_token: 'access-token', token_type: 'bearer' }
    expect(await authApi.login('customer@example.test', 'strong-pass-1')).toEqual(
      responseBody,
    )
    expect(requests[1].url).toBe('/auth/login')
    expect(readBody(requests[1])).toEqual({
      email: 'customer@example.test',
      password: 'strong-pass-1',
    })

    responseBody = userResponse
    expect(await authApi.currentUser()).toEqual(userResponse)
    expect(requests[2].url).toBe('/auth/me')
  })

  it('uses the documented event search fields and API base URL', async () => {
    responseBody = [eventResponse]
    const filters = {
      name: 'concert',
      venue: 'town',
      category: 'Music',
      date: '2026-12-20',
      min_price: '10.00',
      max_price: '30.00',
      offset: 0,
      limit: 20,
    }

    expect(await eventsApi.search(filters)).toEqual([eventResponse])
    expect(requests[0].url).toBe('/events/search')
    expect(requests[0].baseURL).toBe('/api')
    expect(requests[0].params).toEqual(filters)
  })

  it('books and cancels using the assessment endpoint paths and response fields', async () => {
    responseBody = bookingResponse
    expect(
      await eventsApi.book(eventResponse.id, { tickets: 2 }),
    ).toEqual(bookingResponse)
    expect(requests[0].url).toBe(`/events/${eventResponse.id}/book`)
    expect(readBody(requests[0])).toEqual({ tickets: 2 })

    responseBody = [bookingResponse]
    expect(await bookingsApi.mine()).toEqual([bookingResponse])
    expect(requests[1].url).toBe('/bookings/me')

    responseBody = { ...bookingResponse, status: 'CANCELLED' }
    expect(await bookingsApi.cancel(bookingResponse.id)).toEqual(responseBody)
    expect(requests[2].url).toBe(`/bookings/${bookingResponse.id}/cancel`)
  })

  it('calls the admin create, update, add-seats, and delete endpoints', async () => {
    responseBody = eventResponse
    const newEvent = {
      event_code: 'LIVE-001',
      name: 'Live concert',
      venue_name: 'Town Hall',
      starts_at: eventResponse.starts_at,
      ends_at: eventResponse.ends_at,
      ticket_price: '25.00',
      total_seats: 80,
      status: 'PUBLISHED' as const,
    }
    await eventsApi.create(newEvent)
    await eventsApi.update(eventResponse.id, { total_seats: 90 })
    await eventsApi.addSeats(eventResponse.id, 10)
    await eventsApi.delete(eventResponse.id)

    expect(requests.map(({ method, url }) => [method, url])).toEqual([
      ['post', '/events'],
      ['put', `/events/${eventResponse.id}`],
      ['post', `/events/${eventResponse.id}/add-seats`],
      ['delete', `/events/${eventResponse.id}`],
    ])
    expect(readBody(requests[0])).toEqual(newEvent)
    expect(readBody(requests[1])).toEqual({ total_seats: 90 })
    expect(readBody(requests[2])).toEqual({ additional_seats: 10 })
  })
})

function readBody(config: InternalAxiosRequestConfig): unknown {
  return typeof config.data === 'string' ? JSON.parse(config.data) : config.data
}
