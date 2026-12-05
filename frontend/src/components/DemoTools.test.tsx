import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { renderApp, SERVER_NOW, stubApi } from '@/test/render'

const HEALTH = { status: 'ok', server_now: SERVER_NOW, demo_mode: true }

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('시연 도구', () => {
  it('DEMO_MODE가 아니면 시연 모드 표시를 그리지 않는다', async () => {
    stubApi({ 'GET /health': { body: { ...HEALTH, demo_mode: false } } })
    renderApp()
    await screen.findByText('1층 일반열람실')
    expect(screen.queryByRole('button', { name: /시연 도구 열기/ })).not.toBeInTheDocument()
  })

  it('시연 시계를 옮기고 만든 알림 수를 알려 준다', async () => {
    const fetchMock = stubApi({
      'GET /health': { body: HEALTH },
      'POST /demo/clock': {
        body: {
          server_now: '2026-12-02T14:10:00+09:00',
          offset_seconds: 600,
          tick: { ended: 0, checkin_reminders: 1, end_reminders: 0 },
        },
      },
    })
    const user = userEvent.setup()
    renderApp()

    await user.click(await screen.findByRole('button', { name: /시연 모드.*시연 도구 열기/ }))
    const sheet = await screen.findByRole('dialog', { name: '시연 도구' })
    await user.click(within(sheet).getByRole('button', { name: '+10분' }))

    expect(await within(sheet).findByRole('status')).toHaveTextContent(
      '시연 시계를 옮겼습니다(지금 12월 2일 14:10). 입실 확인 알림 1건을 만들었습니다.',
    )
    const call = fetchMock.mock.calls.find(([url]) => String(url) === '/api/demo/clock')
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ advance_minutes: 10 })
  })

  it('초기화는 한 번 더 확인한 뒤 요청한다', async () => {
    const fetchMock = stubApi({
      'GET /health': { body: HEALTH },
      'POST /demo/reset': { body: { server_now: SERVER_NOW, offset_seconds: 0 } },
    })
    const user = userEvent.setup()
    renderApp()

    await user.click(await screen.findByRole('button', { name: /시연 도구 열기/ }))
    const sheet = await screen.findByRole('dialog', { name: '시연 도구' })
    await user.click(within(sheet).getByRole('button', { name: '시연 데이터 초기화' }))
    expect(fetchMock.mock.calls.some(([url]) => String(url) === '/api/demo/reset')).toBe(false)

    await user.click(within(sheet).getByRole('button', { name: '초기화 확인' }))
    expect(await within(sheet).findByRole('status')).toHaveTextContent('시연 데이터를 지우고')
  })
})
