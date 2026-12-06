import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, api, onServerClockChange, serverNow } from './api'

function respond(status: number, body: unknown) {
  return vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }))
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('api', () => {
  it('/api 아래 경로를 부르고 학번 헤더와 JSON 본문을 보낸다', async () => {
    const fetchMock = respond(201, { server_now: '2026-12-02T14:00:00+09:00', usage: {} })
    vi.stubGlobal('fetch', fetchMock)

    await api('/usages', { method: 'POST', studentNo: '2026000001', body: { seat_no: 'A-01' } })

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/usages')
    expect(init.method).toBe('POST')
    expect(init.headers).toEqual({
      'X-Student-No': '2026000001',
      'Content-Type': 'application/json',
    })
    expect(init.body).toBe('{"seat_no":"A-01"}')
  })

  it('오류 응답의 code와 message를 ApiError로 돌려준다', async () => {
    vi.stubGlobal(
      'fetch',
      respond(409, {
        code: 'TOO_EARLY',
        message: '연장은 17:00부터 할 수 있습니다(종료 18:00).',
        server_now: '2026-12-02T14:00:00+09:00',
      }),
    )

    const error = await api('/usages/1/extend', { method: 'POST' }).catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      status: 409,
      code: 'TOO_EARLY',
      message: '연장은 17:00부터 할 수 있습니다(종료 18:00).',
    })
  })

  it('서버에 닿지 못하면 연결 오류 문구를 준다', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    await expect(api('/seats')).rejects.toMatchObject({ status: 0, code: 'NETWORK_ERROR' })
  })

  it('응답의 server_now로 서버 시각을 맞춘다', async () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-02T05:00:00Z'))
    vi.stubGlobal('fetch', respond(200, { server_now: '2026-12-02T14:10:00+09:00' }))

    await api('/health')
    expect(new Date(serverNow()).toISOString()).toBe('2026-12-02T05:10:00.000Z')

    vi.advanceTimersByTime(5_000)
    expect(new Date(serverNow()).toISOString()).toBe('2026-12-02T05:10:05.000Z')
  })

  it('서버 시계 차이가 크게 바뀔 때만 구독자에게 알린다', async () => {
    const listener = vi.fn()
    const unsubscribe = onServerClockChange(listener)
    vi.stubGlobal('fetch', respond(200, { server_now: '2030-01-01T09:00:00+09:00' }))
    await api('/health')
    expect(listener).toHaveBeenCalledTimes(1)
    vi.stubGlobal('fetch', respond(200, { server_now: new Date(serverNow()).toISOString() }))
    await api('/health')
    expect(listener).toHaveBeenCalledTimes(1)
    unsubscribe()
  })
})
