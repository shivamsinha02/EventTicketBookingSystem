import { api } from './client'
import type {
  AuthToken,
  Booking,
  BookingCreate,
  Event,
  EventCreate,
  EventSearch,
  User,
} from '../types/api'

export const authApi = {
  register: async (email: string, password: string): Promise<User> =>
    (await api.post<User>('/auth/register', { email, password })).data,
  login: async (email: string, password: string): Promise<AuthToken> =>
    (await api.post<AuthToken>('/auth/login', { email, password })).data,
  currentUser: async (): Promise<User> =>
    (await api.get<User>('/auth/me')).data,
}

export const eventsApi = {
  list: async (): Promise<Event[]> =>
    (await api.get<Event[]>('/events')).data,
  search: async (filters: EventSearch): Promise<Event[]> =>
    (await api.get<Event[]>('/events/search', { params: filters })).data,
  get: async (eventId: string): Promise<Event> =>
    (await api.get<Event>(`/events/${eventId}`)).data,
  book: async (eventId: string, booking: BookingCreate): Promise<Booking> =>
    (await api.post<Booking>(`/events/${eventId}/book`, booking)).data,
  create: async (event: EventCreate): Promise<Event> =>
    (await api.post<Event>('/events', event)).data,
  update: async (
    eventId: string,
    changes: Partial<EventCreate>,
  ): Promise<Event> =>
    (await api.put<Event>(`/events/${eventId}`, changes)).data,
  addSeats: async (
    eventId: string,
    additionalSeats: number,
  ): Promise<Event> =>
    (
      await api.post<Event>(`/events/${eventId}/add-seats`, {
        additional_seats: additionalSeats,
      })
    ).data,
  delete: async (eventId: string): Promise<void> => {
    await api.delete(`/events/${eventId}`)
  },
}

export const bookingsApi = {
  mine: async (): Promise<Booking[]> =>
    (await api.get<Booking[]>('/bookings/me')).data,
  cancel: async (bookingId: string): Promise<Booking> =>
    (await api.post<Booking>(`/bookings/${bookingId}/cancel`)).data,
}
