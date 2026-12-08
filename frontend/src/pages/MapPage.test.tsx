import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { renderApp, SERVER_NOW, stubApi } from '@/test/render'

const seat = (seat_no: string, x: number, y: number, window: boolean, status: string) => ({
  seat_no,
  x,
  y,
  window,
  outlet: true,
  partition: false,
  status,
})

// 학교 앱 배치도 좌표: 1번은 가운데 아래, 105번은 맨 위 창가 줄
const SEATS = [
  seat('1', 1004, 758, false, 'available'),
  seat('2', 1004, 805, false, 'occupied'),
  seat('31', 967, 1065, true, 'available'),
  seat('105', 1366, 41, true, 'disabled'),
]

function availableReply(window: boolean) {
  const seats = SEATS.filter((s) => s.status === 'available' && (!window || s.window))
  return { body: { server_now: SERVER_NOW, status_updated_at: SERVER_NOW, stale: false, warning: null, matched_count: seats.length, seats } }
}

function stubSeats() {
  return stubApi({
    'GET /seats': {
      body: {
        server_now: SERVER_NOW,
        status_updated_at: SERVER_NOW,
        stale: false,
        summary: { total: 4, available: 2, available_window: 1, available_outlet: 2, available_partition: 0 },
        seats: SEATS,
      },
    },
    'GET /seats/available': availableReply(false),
    'GET /seats/available?window=true': availableReply(true),
  })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('좌석 배치도', () => {
  it('전체 요약·빠른 선택·전 좌석 콘센트 표시를 보여 주고 창가 조건만 둔다', async () => {
    stubSeats()
    renderApp('/map')

    expect(await screen.findByText('14:00 갱신')).toBeInTheDocument()
    expect(screen.getByText(/^빈자리\s+\/\s*전체/)).toHaveTextContent('빈자리 2 / 전체 4석')
    const quick = screen.getByRole('region', { name: '조건에 맞는 빈자리' })
    expect(within(quick).getAllByRole('button').map((button) => button.textContent)).toEqual(['1번', '31번'])
    const conditions = screen.getByRole('group', { name: '좌석 조건' })
    expect(within(conditions).getAllByRole('button').map((button) => button.textContent)).toEqual(['창가'])
    expect(screen.getByRole('list', { name: '좌석 표시' })).toHaveTextContent('전 좌석 콘센트')
    expect(screen.queryByText(/존$/)).not.toBeInTheDocument()
  })

  it('학교 앱 배치도 좌표대로 좌석을 놓고 빈자리만 누를 수 있다', async () => {
    stubSeats()
    renderApp('/map')

    const map = await screen.findByRole('region', { name: '좌석 배치' })
    const top = within(map).getByRole('button', { name: '105번 창가 사용 중지' })
    const bottom = within(map).getByRole('button', { name: '31번 창가 빈자리' })
    expect(parseFloat(top.style.top)).toBeLessThan(parseFloat(bottom.style.top))
    expect(top.style.width).toBe('40px')
    expect(top).toBeDisabled()
    expect(within(map).getByRole('button', { name: '2번 이용 중' })).toBeDisabled()
    expect(within(map).getByRole('button', { name: '1번 빈자리' })).toBeEnabled()
  })

  it('창가를 고르면 창가가 아닌 빈자리는 누를 수 없고, 좌석을 누르면 배정 완료 시트가 열린다', async () => {
    stubSeats()
    const user = userEvent.setup()
    renderApp('/map')

    await user.click(await screen.findByRole('button', { name: '창가' }))
    const map = screen.getByRole('region', { name: '좌석 배치' })
    expect(within(map).getByRole('button', { name: '1번 빈자리' })).toBeDisabled()
    const quick = screen.getByRole('region', { name: '조건에 맞는 빈자리' })
    expect(await within(quick).findByText('1석')).toBeInTheDocument()

    await user.click(within(map).getByRole('button', { name: '31번 창가 빈자리' }))
    const sheet = await screen.findByRole('dialog', { name: '31번' })
    expect(within(sheet).getByRole('button', { name: '배정 완료' })).toBeInTheDocument()
  })
})
