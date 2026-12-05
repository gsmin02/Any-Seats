import { screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { renderApp, SERVER_NOW, stubApi } from '@/test/render'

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
