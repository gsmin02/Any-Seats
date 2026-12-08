// app-server 응답 형식(docs/api.md). 시각은 모두 서울 시각 ISO 8601 문자열이다.

export type SeatStatus = 'available' | 'occupied' | 'unknown' | 'disabled'

export interface Seat {
  /** 학교 앱과 같은 좌석 번호. 화면에는 '105번'처럼 쓴다. */
  seat_no: string
  /** 학교 앱 배치도의 좌석 중심 좌표(px) */
  x: number
  y: number
  window: boolean
  outlet: boolean
  partition: boolean
  status: SeatStatus
}

export interface SeatsResponse {
  server_now: string
  status_updated_at: string | null
  stale: boolean
  summary: {
    total: number
    available: number
    available_window: number
    available_outlet: number
    available_partition: number
  }
  seats: Seat[]
}

/** 조건 검색 조건. true면 그 속성이 있는 좌석만, 없으면 따지지 않는다. */
export interface SeatConditions {
  window?: boolean
  outlet?: boolean
  partition?: boolean
}

export interface AvailableSeatsResponse {
  server_now: string
  status_updated_at: string | null
  stale: boolean
  warning: string | null
  matched_count: number
  seats: Seat[]
}

export interface ChatReply {
  answer: string
  /** 확인 불가로 끝난 사유. 확인한 답이면 null */
  fallback?: 'no_evidence' | 'tool_error' | 'timeout' | null
  citations: string[]
  card: { type: 'RECOMMEND_CARD'; seats: Seat[]; guidance: string } | null
}

export interface OpeningHoursResponse {
  server_now: string
  is_open: boolean
  closes_at: string | null
  next_opens_at: string | null
  regular_hours: { open: string; close: string }
  /** exam: 지금이 관리자가 등록한 시험기간 안(24시간 개방), regular: 평시 */
  mode: 'regular' | 'exam'
  /** 진행 중이거나 앞으로 올 시험기간(시작 순) */
  exam_periods: { starts_at: string; ends_at: string }[]
}

export interface HealthResponse {
  status: 'ok'
  server_now: string
  demo_mode: boolean
}

export interface ExamPeriod {
  id: number
  starts_at: string
  ends_at: string
  note: string | null
  created_at: string
}

export interface ExamPeriodsResponse {
  server_now: string
  exam_periods: ExamPeriod[]
}

export interface ExamPeriodResponse {
  server_now: string
  exam_period: ExamPeriod
}

export interface ClockResponse {
  server_now: string
  offset_seconds: number
  tick: { ended: number; checkin_reminders: number; end_reminders: number }
}

export interface Usage {
  id: number
  seat_no: string
  status: 'ACTIVE' | 'ENDED'
  started_at: string
  ends_at: string
  checkin_deadline: string
  extension_count: number
  ended_at: string | null
  end_reason: 'RETURNED' | 'EXPIRED' | 'CLOSED' | null
}

export interface UsageResponse {
  server_now: string
  usage: Usage
}

export interface RegisteredUsageResponse extends UsageResponse {
  /** 첫 폐관 때문에 1회 이용 시간보다 짧게 기록했는지 */
  shortened: boolean
}

export interface MyUsageResponse {
  server_now: string
  usage: Usage | null
}

export type NotificationKind =
  | 'usage_started'
  | 'checkin_reminder'
  | 'end_reminder'
  | 'usage_extended'
  | 'usage_ended'

export interface AppNotification {
  id: number
  kind: NotificationKind
  title: string
  body: string
  reference_at: string | null
  created_at: string
  read_at: string | null
  /** 효력. 연장 등으로 효력을 잃은 예고는 false이고 배지에서 빠진다. */
  valid: boolean
}

export interface NotificationsResponse {
  server_now: string
  unread_count: number
  notifications: AppNotification[]
}

export interface NotificationReadResponse {
  server_now: string
  notification: AppNotification
  unread_count: number
}
