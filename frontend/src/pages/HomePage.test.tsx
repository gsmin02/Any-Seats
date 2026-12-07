import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { renderApp, SERVER_NOW, signIn, stubApi } from '@/test/render'

const REGULAR = {
  server_now: SERVER_NOW,
  is_open: true,
  closes_at: '2026-12-02T22:00:00+09:00',
  next_opens_at: null,
  regular_hours: { open: '07:00', close: '22:00' },
  mode: 'regular',
  exam_periods: [],
}

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('HomePage 운영 모드 배지', () => {
  it('평시에는 평시 배지와 평소 운영 시간을 보여 준다', async () => {
    stubApi({ 'GET /opening-hours': { body: REGULAR } })
    renderApp()
    expect(await screen.findByText('평시')).toBeInTheDocument()
    expect(screen.getByText('22:00까지 운영')).toBeInTheDocument()
    expect(screen.getByText('평시 07:00~22:00')).toBeInTheDocument()
  })

  it('시험기간에는 24시간 개방 배지와 연속 개방 구간을 보여 준다', async () => {
    const period = { starts_at: '2026-12-02T07:00:00+09:00', ends_at: '2026-12-05T22:00:00+09:00' }
    stubApi({
      'GET /opening-hours': {
        body: { ...REGULAR, mode: 'exam', closes_at: period.ends_at, exam_periods: [period] },
      },
    })
    renderApp()
    expect(await screen.findByText('시험기간 24시간 개방')).toBeInTheDocument()
    expect(screen.getByText('12월 5일 22:00까지 운영')).toBeInTheDocument()
    expect(screen.getByText('시험기간 12월 2일 07:00~12월 5일 22:00 연속 개방')).toBeInTheDocument()
  })

  it('평시에 예정된 시험기간을 함께 알려 준다', async () => {
    const period = { starts_at: '2026-12-14T07:00:00+09:00', ends_at: '2026-12-18T22:00:00+09:00' }
    stubApi({ 'GET /opening-hours': { body: { ...REGULAR, exam_periods: [period] } } })
    renderApp()
    expect(
      await screen.findByText('평시 07:00~22:00 · 다음 시험기간 12월 14일 07:00~12월 18일 22:00'),
    ).toBeInTheDocument()
  })
})

const seat = (seat_no: string, status: string) => ({
  seat_no,
  zone: seat_no[0],
  row: 1,
  col: Number(seat_no.slice(2)),
  window: false,
  outlet: false,
  partition: false,
  status,
})

const SEATS = {
  server_now: SERVER_NOW,
  status_updated_at: '2026-12-02T13:59:40+09:00',
  stale: false,
  summary: { total: 4, available: 1, available_window: 0, available_outlet: 0, available_partition: 0 },
  seats: [seat('A-01', 'available'), seat('A-02', 'occupied'), seat('B-01', 'occupied'), seat('B-02', 'disabled')],
}

describe('HomePage 잔여석과 내 이용', () => {
  it('잔여석과 이용률 진행 바로 혼잡도를 보여 준다', async () => {
    stubApi({ 'GET /opening-hours': { body: REGULAR }, 'GET /seats': { body: SEATS } })
    renderApp()
    const bar = await screen.findByRole('progressbar', { name: '이용률' })
    expect(bar).toHaveAttribute('aria-valuenow', '75')
    expect(screen.getByText('이용률 75% · 보통')).toBeInTheDocument()
    expect(screen.getByText('13:59 갱신')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '빈자리 찾기' })).toHaveAttribute('href', '/map')
  })

  it('학번이 없으면 카드 안에서 바로 학번을 입력하게 한다', async () => {
    stubApi({ 'GET /opening-hours': { body: REGULAR } })
    const user = userEvent.setup()
    renderApp()
    const card = screen.getByRole('region', { name: '내 이용' })
    expect(within(card).getByText('학번을 입력하면 이용 시간을 볼 수 있습니다.')).toBeInTheDocument()
    await user.click(within(card).getByRole('button', { name: '학번 입력' }))
    expect(await screen.findByRole('dialog', { name: '학번과 이름' })).toBeInTheDocument()
  })

  it('이용 중이면 좌석·남은 시간 행에서 내 이용으로 이동한다', async () => {
    signIn()
    stubApi({
      'GET /opening-hours': { body: REGULAR },
      'GET /me/usage': {
        body: {
          server_now: SERVER_NOW,
          usage: {
            id: 1,
            seat_no: 'A-01',
            status: 'ACTIVE',
            started_at: SERVER_NOW,
            ends_at: '2026-12-02T18:00:00+09:00',
            checkin_deadline: '2026-12-02T14:20:00+09:00',
            extension_count: 0,
            ended_at: null,
            end_reason: null,
          },
        },
      },
    })
    renderApp()
    const row = await screen.findByRole('link', { name: /^A-01석 이용 중, 남은 시간 \d:\d\d:\d\d$/ })
    expect(row).toHaveAttribute('href', '/me')
    expect(within(row).getByText('18:00 종료 예정')).toBeInTheDocument()
  })
})
