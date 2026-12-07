import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { renderApp, SERVER_NOW, stubApi } from '@/test/render'

const seat = (seat_no: string, status: string) => ({
  seat_no,
  zone: seat_no[0],
  row: 1,
  col: Number(seat_no.slice(2)),
  window: true,
  outlet: false,
  partition: false,
  status,
})

const SEATS = [seat('A-01', 'available'), seat('A-02', 'available'), seat('A-03', 'occupied'), seat('B-01', 'disabled')]

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('좌석 배치도', () => {
  it('잔여석 요약·빠른 선택·존별 빈자리 수를 보여 준다', async () => {
    stubApi({
      'GET /seats': {
        body: {
          server_now: SERVER_NOW,
          status_updated_at: SERVER_NOW,
          stale: false,
          summary: { total: 4, available: 2, available_window: 2, available_outlet: 0, available_partition: 0 },
          seats: SEATS,
        },
      },
      'GET /seats/available': {
        body: { server_now: SERVER_NOW, status_updated_at: SERVER_NOW, stale: false, warning: null, matched_count: 2, seats: SEATS.slice(0, 2) },
      },
    })
    renderApp('/map')

    expect(await screen.findByText('14:00 갱신')).toBeInTheDocument()
    const quick = screen.getByRole('region', { name: '조건에 맞는 빈자리' })
    expect(within(quick).getAllByRole('button').map((button) => button.textContent)).toEqual(['A-01', 'A-02'])
    expect(within(screen.getByRole('region', { name: 'A존' })).getByText(/^빈자리/)).toHaveTextContent('빈자리 2 / 3석')
    expect(within(screen.getByRole('region', { name: 'B존' })).getByText(/^빈자리/)).toHaveTextContent('빈자리 0 / 1석')
    expect(screen.queryByText(/테두리가 있는 빈자리/)).not.toBeInTheDocument()
  })
})
