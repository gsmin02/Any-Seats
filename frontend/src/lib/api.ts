// app-server 호출. 화면(web)에서는 Nginx가 /api를 app-server로 넘긴다(docs/api.md).

const BASE = '/api'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  /** 오류 응답의 추가 정보(usage, alternatives, available_from 등) */
  readonly details: Record<string, unknown>

  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

// 서버 공통 시계와 이 기기 시계의 차이. 시연 시계를 옮기면 다음 응답에서 따라간다(ADR 0007).
let serverOffsetMs = 0

/** 서버 시각(ms). 화면의 타이머와 상대 시각은 이 값을 기준으로 계산한다. */
export function serverNow(): number {
  return Date.now() + serverOffsetMs
}

const clockListeners = new Set<() => void>()

/** 서버 시계 차이가 바뀌면(첫 응답, 시연 시계 이동) 알린다. 해제 함수를 돌려준다. */
export function onServerClockChange(listener: () => void): () => void {
  clockListeners.add(listener)
  return () => clockListeners.delete(listener)
}

function syncServerClock(body: unknown) {
  const iso = (body as { server_now?: unknown } | null)?.server_now
  if (typeof iso !== 'string') return
  const time = Date.parse(iso)
  if (Number.isNaN(time)) return
  const previous = serverOffsetMs
  serverOffsetMs = time - Date.now()
  // 응답 지연으로 생기는 작은 흔들림은 무시하고, 화면 시각이 눈에 띄게 바뀔 때만 알린다.
  if (Math.abs(serverOffsetMs - previous) > 1000) clockListeners.forEach((listener) => listener())
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  /** 학번 간이 식별(ADR 0014). /me/*와 '연장 완료'·'반납 완료'에 필요하다. */
  studentNo?: string
  /** 관리자 API(/admin/*)의 ADMIN_TOKEN 값(ADR 0031). */
  adminToken?: string
  body?: unknown
  signal?: AbortSignal
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {}
  if (options.studentNo) headers['X-Student-No'] = options.studentNo
  if (options.adminToken) headers['X-Admin-Token'] = options.adminToken
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'

  let response: Response
  try {
    response = await fetch(BASE + path, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    })
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', '서버에 연결할 수 없습니다. 잠시 뒤 다시 시도해 주세요.')
  }

  const body: unknown = await response.json().catch(() => null)
  syncServerClock(body)
  if (!response.ok) {
    const error = body as ({ code?: string; message?: string } & Record<string, unknown>) | null
    throw new ApiError(
      response.status,
      error?.code ?? `HTTP_${response.status}`,
      error?.message ?? '요청을 처리하지 못했습니다. 잠시 뒤 다시 시도해 주세요.',
      error ?? {},
    )
  }
  return body as T
}

/** 화면에 보여 줄 오류 문장. 서버의 message는 그대로 보여 줄 수 있는 문장이다. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : '알 수 없는 오류가 났습니다.'
}
