// 서버 상태 조회와 버튼 동작. 알림·내 이용은 15초마다, 버튼을 누른 직후에도 다시 읽는다(ADR 0009).

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/lib/api'
import type {
  AvailableSeatsResponse,
  MyUsageResponse,
  NotificationReadResponse,
  NotificationsResponse,
  OpeningHoursResponse,
  SeatConditions,
  SeatsResponse,
  UsageResponse,
} from '@/lib/types'

export const NOTIFICATION_POLL_MS = 15_000
const USAGE_POLL_MS = 15_000
const SEAT_POLL_MS = 30_000
const HOURS_POLL_MS = 60_000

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
      api<UsageResponse>('/usages', {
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
