import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { EventsPage } from './EventsPage'

const eventsApiMock = vi.hoisted(() => ({
  list: vi.fn(),
  search: vi.fn(),
}))

vi.mock('../api/resources', () => ({
  eventsApi: eventsApiMock,
}))

describe('EventsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows the loading state while the events request is pending', () => {
    eventsApiMock.list.mockReturnValue(new Promise(() => {}))
    render(
      <MemoryRouter>
        <EventsPage />
      </MemoryRouter>,
    )
    expect(screen.getByRole('status')).toHaveTextContent(
      'Loading upcoming events',
    )
  })

  it('shows an empty state when the API returns no events', async () => {
    eventsApiMock.list.mockResolvedValue([])
    render(
      <MemoryRouter>
        <EventsPage />
      </MemoryRouter>,
    )
    expect(await screen.findByText('No events found')).toBeInTheDocument()
  })

  it('shows an error when the API request fails', async () => {
    eventsApiMock.list.mockRejectedValue(new Error('offline'))
    render(
      <MemoryRouter>
        <EventsPage />
      </MemoryRouter>,
    )
    expect(
      await screen.findByText('Could not load events.'),
    ).toBeInTheDocument()
  })
})
