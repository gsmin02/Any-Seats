import { Armchair } from 'lucide-react'
import { useState } from 'react'

import { AssignmentSheet } from '@/components/AssignmentSheet'
import { Button } from '@/components/ui/button'
import { Toggle } from '@/components/ui/toggle'
import { useAvailableSeats, useSeats } from '@/hooks/queries'
import { errorMessage } from '@/lib/api'
import { formatHm } from '@/lib/time'
import { SEAT_ATTRIBUTES } from '@/lib/seat-attributes'
import type { Seat, SeatConditions, SeatStatus } from '@/lib/types'

const STATUS_LABEL: Record<SeatStatus, string> = {
  available: '빈자리',
  occupied: '이용 중',
  unknown: '현황 없음',
  disabled: '사용 중지',
}

export function MapPage() {
  const map = useSeats()
  const [conditions, setConditions] = useState<SeatConditions>({})
  const suggestions = useAvailableSeats(conditions)
  const [selected, setSelected] = useState<Seat | null>(null)
  const seats = map.data?.seats ?? []
  const zones = [...new Set(seats.map((seat) => seat.zone))]
  const isFiltered = SEAT_ATTRIBUTES.some(({ key }) => conditions[key])

  return (
    <div className="grid gap-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">좌석 배치도</h1>
        <p className="mt-1 text-sm text-muted-foreground">1층 러닝랩 · 시연용 배치</p>
      </div>

      <section className="grid gap-3 rounded-2xl border bg-card p-4" aria-label="빈자리 찾기">
        {map.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(map.error)}</p>}
        {map.isPending && <p role="status" className="text-sm text-muted-foreground">불러오는 중…</p>}
        {map.data && (
          <div className="flex items-baseline justify-between gap-2">
            <p className="text-sm text-muted-foreground">
              빈자리 <strong className="text-2xl font-bold text-primary">{map.data.summary.available}</strong>
              {' / '}{map.data.summary.total}석
            </p>
            <p className="text-xs text-muted-foreground">
              {map.data.status_updated_at ? `${formatHm(map.data.status_updated_at)} 갱신` : '갱신 기록 없음'}
            </p>
          </div>
        )}
        <div className="flex flex-wrap gap-2" role="group" aria-label="좌석 조건">
          {SEAT_ATTRIBUTES.map(({ key, label, icon: Icon }) => (
            <Toggle
              key={key}
              variant="outline"
              className="h-11 rounded-full bg-card px-3.5 aria-pressed:border-primary aria-pressed:bg-secondary aria-pressed:text-primary"
              pressed={Boolean(conditions[key])}
              onPressedChange={(pressed) => setConditions((previous) => ({ ...previous, [key]: pressed }))}
            >
              <Icon aria-hidden />{label}
            </Toggle>
          ))}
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
                      <Armchair aria-hidden />{seat.seat_no}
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
        </ul>
      </section>

      {zones.map((zone) => {
        const zoneSeats = seats.filter((seat) => seat.zone === zone)
        const columns = Math.max(...zoneSeats.map((seat) => seat.col))
        return (
          <section key={zone} className="grid gap-3 rounded-2xl border bg-card p-4" aria-labelledby={`zone-${zone}`}>
            <div className="flex items-baseline justify-between gap-2">
              <h2 id={`zone-${zone}`} className="font-semibold">{zone}존</h2>
              <p className="text-xs text-muted-foreground">
                빈자리 <strong className="text-sm font-semibold text-primary tabular-nums">{zoneSeats.filter((seat) => seat.status === 'available').length}</strong>
                {' / '}{zoneSeats.length}석
              </p>
            </div>
            <div className="grid gap-1" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>
              {zoneSeats.map((seat) => {
                const matches = SEAT_ATTRIBUTES.every(({ key }) => !conditions[key] || seat[key])
                const available = seat.status === 'available'
                const selectable = available && matches
                return (
                  <button
                    key={seat.seat_no}
                    type="button"
                    aria-label={`${seat.seat_no} ${STATUS_LABEL[seat.status]}`}
                    disabled={!selectable}
                    onClick={() => setSelected(seat)}
                    style={{ gridColumn: seat.col, gridRow: seat.row }}
                    className={`flex min-h-11 items-center justify-center rounded-md text-xs font-semibold tabular-nums transition-colors ${selectable ? 'border-2 border-primary bg-card text-accent-foreground hover:bg-primary hover:text-primary-foreground' : seat.status === 'disabled' ? 'border border-dashed border-muted-foreground text-muted-foreground' : 'bg-muted text-muted-foreground'} ${isFiltered && available && !matches ? 'opacity-60' : ''}`}
                  >
                    {seat.seat_no.split('-')[1]}
                  </button>
                )
              })}
            </div>
          </section>
        )
      })}
      {selected && <AssignmentSheet seat={selected} onClose={() => setSelected(null)} />}
    </div>
  )
}
