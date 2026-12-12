export type UserRole = 'CUSTOMER' | 'ADMIN'

export type EventStatus = 'DRAFT' | 'PUBLISHED'

export type BookingStatus = 'CONFIRMED' | 'CANCELLED'

export interface User {
  id: string
  email: string
  role: UserRole
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface AuthToken {
  access_token: string
  token_type: 'bearer'
}

export interface Event {
  id: string
  event_code: string
  name: string
  description: string | null
  venue_name: string
  venue_address: string | null
  category: string | null
  starts_at: string
  ends_at: string
  ticket_price: string
  total_seats: number
  remaining_seats: number
  status: EventStatus
  created_at: string
  updated_at: string
}

export interface EventCreate {
  event_code: string
  name: string
  description?: string | null
  venue_name: string
  venue_address?: string | null
  category?: string | null
  starts_at: string
  ends_at: string
  ticket_price: string
  total_seats: number
  status: EventStatus
}

export interface EventSearch {
  name?: string
  venue?: string
  category?: string
  date?: string
  min_price?: string
  max_price?: string
  offset?: number
  limit?: number
}

export interface Booking {
  id: string
  user_id: string
  event_id: string
  tickets: number
  unit_price: string
  total_price: string
  status: BookingStatus
  booked_at: string
  cancelled_at: string | null
}

export interface BookingCreate {
  tickets: number
}
