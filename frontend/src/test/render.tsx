// 테스트 도우미: 앱 전체를 메모리 라우터로 그리고, fetch를 경로별 가짜 응답으로 바꾼다.

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { vi } from 'vitest'

import App from '@/App'
import { Toaster } from '@/components/ui/sonner'
import { saveStudent } from '@/lib/student'

export const SERVER_NOW = '2026-12-02T14:00:00+09:00'

type Reply = { status?: number; body: unknown }
type Handler = Reply | ((init: RequestInit) => Reply)

/** "METHOD /path" → 응답. 쿼리 문자열까지 같은 키가 없으면 경로만으로 찾는다. */
export function stubApi(routes: Record<string, Handler>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = String(input).replace(/^\/api/, '')
    const method = init.method ?? 'GET'
    const handler = routes[`${method} ${url}`] ?? routes[`${method} ${url.split('?')[0]}`]
    const reply: Reply = handler
      ? typeof handler === 'function'
        ? handler(init)
        : handler
      : { status: 404, body: { code: 'NOT_FOUND', message: '없는 경로', server_now: SERVER_NOW } }
    return new Response(JSON.stringify(reply.body), { status: reply.status ?? 200 })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

export function signIn(studentNo = '2026000001', name = '김자리') {
  saveStudent({ studentNo, name })
}

export function renderApp(path = '/') {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
      <Toaster />
    </QueryClientProvider>,
  )
}
