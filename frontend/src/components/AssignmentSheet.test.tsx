import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { renderApp, signIn, SERVER_NOW, stubApi } from '@/test/render'

const seat = (seat_no: string, status = 'available') => ({
  seat_no,
  zone: 'A',
  row: 1,
  col: Number(seat_no.slice(2)),
  window: true,
  outlet: true,
  partition: false,
  status,
})

function routes(overrides: Record<string, unknown> = {}, now = SERVER_NOW) {
  const seats = [seat('A-01'), seat('A-07')]
  return {
    'GET /seats': {
      body: {
        server_now: now,
        status_updated_at: now,
        stale: false,
        summary: { total: 2, available: 2, available_window: 2, available_outlet: 2, available_partition: 0 },
        seats,
      },
    },
    'GET /seats/available': {
      body: { server_now: now, status_updated_at: now, stale: false, warning: null, matched_count: 2, seats },
    },
    'GET /opening-hours': {
      body: {
        server_now: now,
        is_open: true,
        closes_at: '2026-12-02T22:00:00+09:00',
        next_opens_at: null,
        regular_hours: { open: '07:00', close: '22:00' },
        mode: 'regular',
        exam_periods: [],
      },
    },
    ...overrides,
  }
}

async function openSheet(user: ReturnType<typeof userEvent.setup>) {
  renderApp('/map')
  await user.click(await screen.findByRole('button', { name: 'A-01 빈자리' }))
  return screen.findByRole('dialog', { name: 'A-01석' })
}

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('배정 완료 시트의 예외 안내', () => {
  it('이미 이용 기록이 있으면 사유와 내 이용 바로가기를 보여 준다', async () => {
    signIn()
    stubApi(
      routes({
        'POST /usages': {
          status: 409,
          body: {
            code: 'ACTIVE_USAGE_EXISTS',
            message: '이미 B-01석 이용 기록이 있습니다(종료 18:00).',
            usage: { id: 1, seat_no: 'B-01', ends_at: '2026-12-02T18:00:00+09:00' },
            server_now: SERVER_NOW,
          },
        },
      }),
    )
    const user = userEvent.setup()
    const sheet = await openSheet(user)
    await user.click(within(sheet).getByRole('button', { name: '배정 완료' }))
    const alert = await within(sheet).findByRole('alert')
    expect(alert).toHaveTextContent('이미 B-01석 이용 기록이 있습니다(종료 18:00).')
    expect(within(alert).getByRole('link', { name: '내 이용에서 확인' })).toHaveAttribute('href', '/me')
  })

  it('다른 이용자가 기록한 좌석이면 다른 빈자리로 바꿀 수 있다', async () => {
    signIn()
    stubApi(
      routes({
        'POST /usages': {
          status: 409,
          body: {
            code: 'SEAT_ALREADY_ASSIGNED',
            message: 'A-01석은 다른 이용자가 이미 배정 완료를 기록했습니다.',
            alternatives: ['A-07'],
            server_now: SERVER_NOW,
          },
        },
      }),
    )
    const user = userEvent.setup()
    const sheet = await openSheet(user)
    await user.click(within(sheet).getByRole('button', { name: '배정 완료' }))
    await user.click(await within(sheet).findByRole('button', { name: 'A-07석으로 바꾸기' }))
    expect(await screen.findByRole('dialog', { name: 'A-07석' })).toBeInTheDocument()
  })

  it('폐관까지 4시간이 안 남으면 줄어든 이용 시간을 먼저 알려 준다', async () => {
    stubApi(routes({}, '2026-12-02T19:30:00+09:00'))
    const user = userEvent.setup()
    const sheet = await openSheet(user)
    expect(await within(sheet).findByText(/폐관 시각 22:00까지 약 150분만 이용합니다/)).toBeInTheDocument()
  })
})

describe('학교 앱 열기 안내', () => {
  it('공식 학교 앱 이름과 배정할 좌석을 안내한다', async () => {
    stubApi(routes())
    const user = userEvent.setup()
    const sheet = await openSheet(user)
    await user.click(within(sheet).getByRole('button', { name: '학교 앱 열기' }))
    expect(within(sheet).getByText(/헤이영 캠퍼스 또는 인덕대학교도서관 앱에서 A-01석을 배정해 주세요/)).toBeVisible()
  })
})
