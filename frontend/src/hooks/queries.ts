// 서버 상태 조회와 버튼 동작. 알림은 10초(ADR 0036), 내 이용은 15초마다 읽고,
// 버튼을 누른 직후에도 다시 읽는다(ADR 0009).

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/lib/api'
import type {
  AvailableSeatsResponse,
  ClockResponse,
  ExamPeriodResponse,
  ExamPeriodsResponse,
  HealthResponse,
  MyUsageResponse,
  NotificationReadResponse,
  NotificationsResponse,
  OpeningHoursResponse,
  RegisteredUsageResponse,
  SeatConditions,
  SeatsResponse,
  UsageResponse,
} from '@/lib/types'

// 정리 작업 10초와 합쳐 시간형 알림을 30초 안에 보여 준다(ADR 0036).
export const NOTIFICATION_POLL_MS = 10_000
const USAGE_POLL_MS = 15_000
const SEAT_POLL_MS = 30_000
const HOURS_POLL_MS = 60_000

/** 서버 상태와 DEMO_MODE 여부. 시연 도구를 보일지 정한다. */
export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: () => api<HealthResponse>('/health'),
    staleTime: 60_000,
  })
}

export function useOpeningHours() {
  return useQuery({
    queryKey: ['opening-hours'],
    queryFn: () => api<OpeningHoursResponse>('/opening-hours'),
    refetchInterval: HOURS_POLL_MS,
  })
}

export function useSeats() {
  return useQuery({
    queryKey: ['seats', 'all'],
    queryFn: () => api<SeatsResponse>('/seats'),
    refetchInterval: SEAT_POLL_MS,
  })
}

function conditionQuery(conditions: SeatConditions): string {
  const params = new URLSearchParams()
  for (const key of ['window', 'outlet', 'partition'] as const) {
    if (conditions[key]) params.set(key, 'true')
  }
  const query = params.toString()
  return query ? `?${query}` : ''
}

export function useAvailableSeats(conditions: SeatConditions) {
  return useQuery({
    queryKey: ['seats', 'available', conditions],
    queryFn: () => api<AvailableSeatsResponse>(`/seats/available${conditionQuery(conditions)}`),
    refetchInterval: SEAT_POLL_MS,
  })
}

export function useMyUsage(studentNo: string | undefined) {
  return useQuery({
    queryKey: ['me', studentNo, 'usage'],
    queryFn: () => api<MyUsageResponse>('/me/usage', { studentNo }),
    enabled: Boolean(studentNo),
    refetchInterval: USAGE_POLL_MS,
  })
}

export function useNotifications(studentNo: string | undefined) {
  return useQuery({
    queryKey: ['me', studentNo, 'notifications'],
    queryFn: () => api<NotificationsResponse>('/me/notifications', { studentNo }),
    enabled: Boolean(studentNo),
    refetchInterval: NOTIFICATION_POLL_MS,
  })
}

/** 기록을 바꾼 뒤(거절돼도) 내 이용·알림·좌석을 바로 다시 읽는다. */
function useRefreshAfterAction() {
  const client = useQueryClient()
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ['me'] }),
      client.invalidateQueries({ queryKey: ['seats'] }),
    ])
}

export function useRegisterUsage() {
  const refresh = useRefreshAfterAction()
  return useMutation({
    mutationFn: (input: { studentNo: string; name: string; seatNo: string }) =>
      api<RegisteredUsageResponse>('/usages', {
        method: 'POST',
        body: { student_no: input.studentNo, name: input.name, seat_no: input.seatNo },
      }),
    onSettled: refresh,
  })
}

export function useExtendUsage(studentNo: string | undefined) {
  const refresh = useRefreshAfterAction()
  return useMutation({
    mutationFn: (usageId: number) =>
      api<UsageResponse>(`/usages/${usageId}/extend`, { method: 'POST', studentNo }),
    onSettled: refresh,
  })
}

export function useReturnUsage(studentNo: string | undefined) {
  const refresh = useRefreshAfterAction()
  return useMutation({
    mutationFn: (usageId: number) =>
      api<UsageResponse>(`/usages/${usageId}/return`, { method: 'POST', studentNo }),
    onSettled: refresh,
  })
}

export function useMarkRead(studentNo: string | undefined) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (notificationId: number) =>
      api<NotificationReadResponse>(`/me/notifications/${notificationId}/read`, {
        method: 'PATCH',
        studentNo,
      }),
    onSettled: () => client.invalidateQueries({ queryKey: ['me', studentNo, 'notifications'] }),
  })
}

export function useMarkAllRead(studentNo: string | undefined) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => api('/me/notifications/read-all', { method: 'POST', studentNo }),
    onSettled: () => client.invalidateQueries({ queryKey: ['me', studentNo, 'notifications'] }),
  })
}

export function useExamPeriods(adminToken: string) {
  return useQuery({
    // 토큰은 캐시 키에 넣지 않는다. 토큰을 바꾸면 화면이 ['admin'] 캐시를 지운다.
    queryKey: ['admin', 'exam-periods'],
    queryFn: () => api<ExamPeriodsResponse>('/admin/exam-periods', { adminToken }),
    enabled: Boolean(adminToken),
    retry: false,
  })
}

/** 시험기간을 바꾼 뒤 관리자 목록과 운영 시간(홈 배지)을 다시 읽는다. */
function useRefreshAfterExamChange() {
  const client = useQueryClient()
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ['admin'] }),
      client.invalidateQueries({ queryKey: ['opening-hours'] }),
    ])
}

export function useRegisterExamPeriod(adminToken: string) {
  const refresh = useRefreshAfterExamChange()
  return useMutation({
    mutationFn: (input: { startDate: string; endDate: string; note: string }) =>
      api<ExamPeriodResponse>('/admin/exam-periods', {
        method: 'POST',
        adminToken,
        body: { start_date: input.startDate, end_date: input.endDate, note: input.note || null },
      }),
    onSettled: refresh,
  })
}

export function useDeleteExamPeriod(adminToken: string) {
  const refresh = useRefreshAfterExamChange()
  return useMutation({
    mutationFn: (periodId: number) =>
      api<ExamPeriodResponse>(`/admin/exam-periods/${periodId}`, { method: 'DELETE', adminToken }),
    onSettled: refresh,
  })
}

/** 시연 시계를 옮기거나 데이터를 초기화하면 시각에 매인 화면을 모두 다시 읽는다. */
function useRefreshEverything() {
  const client = useQueryClient()
  return () => client.invalidateQueries()
}

export function useMoveClock() {
  const refresh = useRefreshEverything()
  return useMutation({
    mutationFn: (change: { advance_minutes: number } | { set_to: string }) =>
      api<ClockResponse>('/demo/clock', { method: 'POST', body: change }),
    onSettled: refresh,
  })
}

export function useResetDemo() {
  const refresh = useRefreshEverything()
  return useMutation({
    mutationFn: () => api<{ server_now: string }>('/demo/reset', { method: 'POST' }),
    onSettled: refresh,
  })
}
