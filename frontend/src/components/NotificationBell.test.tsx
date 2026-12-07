import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { renderApp, signIn, SERVER_NOW, stubApi } from '@/test/render'

const notification = (id: number, title: string, overrides: Record<string, unknown> = {}) => ({
  id,
  kind: 'end_reminder',
  title,
  body: 'A-01석 · 더 이용하려면 학교 앱에서 연장한 뒤 ‘연장 완료’를 눌러 주세요.',
  reference_at: SERVER_NOW,
  created_at: SERVER_NOW,
  read_at: null,
  valid: true,
  ...overrides,
})

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('알림함', () => {
  it('학번이 없으면 알림함에서 바로 학번 입력 시트를 연다', async () => {
    stubApi({})
    const user = userEvent.setup()
    renderApp()

    await user.click(screen.getByRole('button', { name: '알림' }))
    const inbox = await screen.findByRole('dialog', { name: '알림함' })
    await user.click(within(inbox).getByRole('button', { name: '학번 입력' }))

    expect(await screen.findByRole('dialog', { name: '학번과 이름' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog', { name: '알림함' })).not.toBeInTheDocument()
  })

  it('읽지 않은 알림에 읽음 액션을, 효력이 끝난 알림에 지난 알림 배지를 붙인다', async () => {
    signIn()
    const fetchMock = stubApi({
      'GET /me/notifications': {
        body: {
          server_now: SERVER_NOW,
          unread_count: 1,
          notifications: [
            notification(2, '18:00에 이용이 끝납니다'),
            notification(1, '16:00에 이용이 끝납니다', { valid: false, read_at: SERVER_NOW }),
          ],
        },
      },
      'PATCH /me/notifications/2/read': {
        body: { server_now: SERVER_NOW, unread_count: 0, notification: notification(2, '18:00에 이용이 끝납니다') },
      },
    })
    const user = userEvent.setup()
    renderApp()

    await user.click(await screen.findByRole('button', { name: '알림, 읽지 않음 1건' }))
    const inbox = await screen.findByRole('dialog', { name: '알림함' })
    const [fresh, expired] = await within(inbox).findAllByRole('listitem')
    expect(within(fresh).getByRole('heading')).toHaveTextContent('읽지 않음, 18:00에 이용이 끝납니다')
    expect(within(expired).getByText('지난 알림')).toBeInTheDocument()
    expect(within(expired).queryByRole('button')).not.toBeInTheDocument()

    await user.click(within(fresh).getByRole('button', { name: '18:00에 이용이 끝납니다 읽음 처리' }))
    expect(fetchMock.mock.calls.some(([url, init]) => String(url) === '/api/me/notifications/2/read' && init?.method === 'PATCH')).toBe(true)
  })
})
