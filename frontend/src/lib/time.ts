// 화면의 시각 표기. 서버와 같은 Asia/Seoul 기준으로 쓴다.

const TIME_ZONE = 'Asia/Seoul'

const hm = new Intl.DateTimeFormat('ko-KR', {
  timeZone: TIME_ZONE,
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

const monthDay = new Intl.DateTimeFormat('ko-KR', {
  timeZone: TIME_ZONE,
  month: 'numeric',
  day: 'numeric',
})

/** 서울 시각 HH:MM */
export function formatHm(iso: string): string {
  return hm.format(new Date(iso))
}

/** 12월 3일 07:00 */
export function formatDayTime(iso: string): string {
  const parts = monthDay.formatToParts(new Date(iso))
  const month = parts.find((part) => part.type === 'month')?.value
  const day = parts.find((part) => part.type === 'day')?.value
  return `${month}월 ${day}일 ${formatHm(iso)}`
}

const isoDate = new Intl.DateTimeFormat('en-CA', {
  timeZone: TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
})

/** 서울 날짜 YYYY-MM-DD. days만큼 뒤의 날짜도 구한다. */
export function seoulDate(ms: number, days = 0): string {
  return isoDate.format(new Date(ms + days * 86_400_000))
}

/** 같은 서울 날짜면 HH:MM, 다른 날이면 12월 3일 07:00 */
export function formatClosing(iso: string, nowMs: number): string {
  return seoulDate(Date.parse(iso)) === seoulDate(nowMs) ? formatHm(iso) : formatDayTime(iso)
}

/** 남은 시간 H:MM:SS. 지난 시간은 0:00:00이고, 초 미만은 올림한다. */
export function formatRemaining(ms: number): string {
  const total = Math.max(0, Math.ceil(ms / 1000))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const seconds = total % 60
  return `${hours}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}

/** 알림 목록용 상대 시각. nowMs는 서버 시각이다. */
export function formatRelative(iso: string, nowMs: number): string {
  const elapsed = nowMs - Date.parse(iso)
  if (elapsed < 60_000) return '방금'
  if (elapsed < 3600_000) return `${Math.floor(elapsed / 60_000)}분 전`
  if (elapsed < 24 * 3600_000) return `${Math.floor(elapsed / 3600_000)}시간 전`
  return formatDayTime(iso)
}
