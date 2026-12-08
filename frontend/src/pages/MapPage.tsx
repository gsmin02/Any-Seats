import { Armchair, Plug, Sun } from 'lucide-react'
import { useState } from 'react'

import { AssignmentSheet } from '@/components/AssignmentSheet'
import { Button } from '@/components/ui/button'
import { Toggle } from '@/components/ui/toggle'
import { useAvailableSeats, useSeats } from '@/hooks/queries'
import { errorMessage } from '@/lib/api'
import { formatHm } from '@/lib/time'
import type { Seat, SeatStatus } from '@/lib/types'

const STATUS_LABEL: Record<SeatStatus, string> = {
  available: '빈자리',
  occupied: '이용 중',
  unknown: '현황 없음',
  disabled: '사용 중지',
}

// 배치도는 학교 앱 배치도와 같은 공간 배치로 그린다(ADR 0039).
// 좌석 x·y는 학교 앱 배치도의 좌석 중심(px)이고, 화면에서는 SCALE배로 그린다.
const SCALE = 1.05
const SEAT_SIZE = 40
const PADDING = 12
// 학교 앱 배치도에서 사진이 놓인 자리. 좌석이 아니므로 이름 없는 회색 영역으로만 둔다.
const NON_SEAT_AREAS = [
  { x: 84, y: 428, width: 486, height: 302 },
  { x: 84, y: 772, width: 486, height: 304 },
  { x: 796, y: 318, width: 489, height: 324 },
]

function layout(seats: Seat[]) {
  const half = SEAT_SIZE / 2 / SCALE
  const left = Math.min(...seats.map((seat) => seat.x - half), ...NON_SEAT_AREAS.map((area) => area.x))
  const top = Math.min(...seats.map((seat) => seat.y - half), ...NON_SEAT_AREAS.map((area) => area.y))
  const right = Math.max(...seats.map((seat) => seat.x + half), ...NON_SEAT_AREAS.map((area) => area.x + area.width))
  const bottom = Math.max(...seats.map((seat) => seat.y + half), ...NON_SEAT_AREAS.map((area) => area.y + area.height))
  const place = (x: number, y: number) => ({ left: (x - left) * SCALE + PADDING, top: (y - top) * SCALE + PADDING })
  return {
    width: (right - left) * SCALE + PADDING * 2,
    height: (bottom - top) * SCALE + PADDING * 2,
    seat: (seat: Seat) => {
      const { left: x, top: y } = place(seat.x, seat.y)
      return { left: x - SEAT_SIZE / 2, top: y - SEAT_SIZE / 2, width: SEAT_SIZE, height: SEAT_SIZE }
    },
    area: (area: (typeof NON_SEAT_AREAS)[number]) => ({
      ...place(area.x, area.y),
      width: area.width * SCALE,
      height: area.height * SCALE,
    }),
  }
}

export function MapPage() {
  const map = useSeats()
  const [windowOnly, setWindowOnly] = useState(false)
  const suggestions = useAvailableSeats(windowOnly ? { window: true } : {})
  const [selected, setSelected] = useState<Seat | null>(null)
  const seats = map.data?.seats ?? []
  const plan = seats.length > 0 ? layout(seats) : null

  return (
    <div className="grid gap-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">좌석 배치도</h1>
        <p className="mt-1 text-sm text-muted-foreground">1층 · 학교 앱과 같은 좌석 번호</p>
      </div>

      <section className="grid gap-3 rounded-2xl border bg-card p-4" aria-label="빈자리 찾기">
        {map.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(map.error)}</p>}
        {map.isPending && <p role="status" className="text-sm text-muted-foreground">불러오는 중…</p>}
        {map.data && (
          <div className="flex items-baseline justify-between gap-2">
            <p className="text-sm text-muted-foreground">
              빈자리 <strong className="text-2xl font-bold text-primary">{map.data.summary.available}</strong>
              {' / '}전체 {map.data.summary.total}석
            </p>
            <p className="text-xs text-muted-foreground">
              {map.data.status_updated_at ? `${formatHm(map.data.status_updated_at)} 갱신` : '갱신 기록 없음'}
            </p>
          </div>
        )}
        <div className="flex flex-wrap gap-2" role="group" aria-label="좌석 조건">
          <Toggle
            variant="outline"
            className="h-11 rounded-full bg-card px-3.5 aria-pressed:border-primary aria-pressed:bg-secondary aria-pressed:text-primary"
            pressed={windowOnly}
            onPressedChange={setWindowOnly}
          >
            <Sun aria-hidden />창가
          </Toggle>
        </div>

        <div className="grid gap-2 border-t pt-3" role="region" aria-labelledby="quick-pick-title">
          <div className="flex items-baseline justify-between gap-2">
            <h2 id="quick-pick-title" className="text-sm font-semibold">조건에 맞는 빈자리</h2>
            {suggestions.data && <span className="text-xs text-muted-foreground">{suggestions.data.matched_count}석</span>}
          </div>
          {suggestions.isError ? (
            <p role="alert" className="text-sm text-destructive">{errorMessage(suggestions.error)}</p>
          ) : suggestions.data ? (
            <>
              {suggestions.data.warning && <p className="text-sm text-warning-foreground">{suggestions.data.warning}</p>}
              {suggestions.data.seats.length === 0 ? (
                <p className="text-sm text-muted-foreground">조건에 맞는 빈자리가 없습니다.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {suggestions.data.seats.map((seat) => (
                    <Button key={seat.seat_no} variant="secondary" className="h-11 rounded-full px-4" onClick={() => setSelected(seat)}>
                      <Armchair aria-hidden />{seat.seat_no}번
                    </Button>
                  ))}
                </div>
              )}
            </>
          ) : <p role="status" className="text-sm text-muted-foreground">찾는 중…</p>}
        </div>

        <ul className="flex flex-wrap gap-x-3 gap-y-1 border-t pt-3 text-xs text-muted-foreground" aria-label="좌석 표시">
          <li className="flex items-center gap-1.5"><span aria-hidden className="size-3.5 rounded border-2 border-primary bg-card" />빈자리</li>
          <li className="flex items-center gap-1.5"><span aria-hidden className="size-3.5 rounded bg-muted" />이용 중</li>
          <li className="flex items-center gap-1.5"><span aria-hidden className="size-3.5 rounded border border-dashed border-muted-foreground" />사용 중지</li>
          <li className="flex items-center gap-1"><Plug aria-hidden className="size-3.5" />전 좌석 콘센트</li>
        </ul>
      </section>

      {plan && (
        <section
          className="max-h-[70dvh] overflow-auto overscroll-contain rounded-2xl border bg-card"
          aria-label="좌석 배치"
          tabIndex={0}
        >
          <div className="relative" style={{ width: plan.width, height: plan.height }}>
            {NON_SEAT_AREAS.map((area) => (
              <div key={`${area.x}-${area.y}`} aria-hidden className="absolute rounded-xl bg-muted/70" style={plan.area(area)} />
            ))}
            {seats.map((seat) => {
              const available = seat.status === 'available'
              const matches = !windowOnly || seat.window
              const selectable = available && matches
              return (
                <button
                  key={seat.seat_no}
                  type="button"
                  aria-label={`${seat.seat_no}번 ${seat.window ? '창가 ' : ''}${STATUS_LABEL[seat.status]}`}
                  disabled={!selectable}
                  onClick={() => setSelected(seat)}
                  style={plan.seat(seat)}
                  className={`absolute flex items-center justify-center rounded-md text-xs font-semibold tabular-nums transition-colors ${selectable ? 'border-2 border-primary bg-card text-accent-foreground hover:bg-primary hover:text-primary-foreground' : seat.status === 'disabled' ? 'border border-dashed border-muted-foreground bg-card text-muted-foreground' : 'bg-muted text-muted-foreground'} ${windowOnly && available && !matches ? 'opacity-60' : ''}`}
                >
                  {seat.seat_no}
                </button>
              )
            })}
          </div>
        </section>
      )}
      {selected && <AssignmentSheet seat={selected} onClose={() => setSelected(null)} />}
    </div>
  )
}
