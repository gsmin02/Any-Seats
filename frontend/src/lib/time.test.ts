import { describe, expect, it } from 'vitest'

import { formatDayTime, formatHm, formatRelative, formatRemaining } from './time'

describe('formatHm', () => {
  it('서울 시각 HH:MM으로 쓴다', () => {
    expect(formatHm('2026-12-02T18:05:00+09:00')).toBe('18:05')
    expect(formatHm('2026-12-02T23:30:00Z')).toBe('08:30')
  })
})

describe('formatDayTime', () => {
  it('날짜와 시각을 함께 쓴다', () => {
    expect(formatDayTime('2026-12-03T07:00:00+09:00')).toBe('12월 3일 07:00')
  })
})

describe('formatRemaining', () => {
  it('남은 시간을 H:MM:SS로 쓴다', () => {
    expect(formatRemaining(4 * 3600_000)).toBe('4:00:00')
    expect(formatRemaining(59 * 60_000 + 5_000)).toBe('0:59:05')
  })

  it('지난 시간은 0으로, 초 미만은 올림한다', () => {
    expect(formatRemaining(-5_000)).toBe('0:00:00')
    expect(formatRemaining(1_200)).toBe('0:00:02')
  })
})

describe('formatRelative', () => {
  const now = Date.parse('2026-12-02T14:30:00+09:00')

  it('가까운 시각은 상대 표기로 쓴다', () => {
    expect(formatRelative('2026-12-02T14:29:40+09:00', now)).toBe('방금')
    expect(formatRelative('2026-12-02T14:20:00+09:00', now)).toBe('10분 전')
    expect(formatRelative('2026-12-02T12:30:00+09:00', now)).toBe('2시간 전')
  })

  it('하루가 넘으면 날짜와 시각을 쓴다', () => {
    expect(formatRelative('2026-12-01T09:00:00+09:00', now)).toBe('12월 1일 09:00')
  })

  it('시연 시계를 뒤로 옮겨 생긴 미래 시각은 방금으로 쓴다', () => {
    expect(formatRelative('2026-12-02T15:00:00+09:00', now)).toBe('방금')
  })
})
