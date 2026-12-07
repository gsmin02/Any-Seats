import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { useNotifications } from '@/hooks/queries'
import { SERVER_NOW, stubApi } from '@/test/render'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

describe('useNotifications', () => {
  it('정리 작업 10초와 합쳐 30초 안에 보이도록 알림을 10초마다 다시 읽는다', async () => {
    vi.useFakeTimers()
    const fetchMock = stubApi({
      'GET /me/notifications': { body: { notifications: [], unread_count: 0, server_now: SERVER_NOW } },
    })
    const reads = () => fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/me/notifications')).length

    renderHook(() => useNotifications('2026000001'), { wrapper })
    await vi.advanceTimersByTimeAsync(0)
    expect(reads()).toBe(1)

    await vi.advanceTimersByTimeAsync(9_000)
    expect(reads()).toBe(1)
    await vi.advanceTimersByTimeAsync(1_000)
    expect(reads()).toBe(2)
    await vi.advanceTimersByTimeAsync(10_000)
    expect(reads()).toBe(3)
  })
})
