import { Armchair } from 'lucide-react'
import { useState } from 'react'

import { AssignmentSheet } from '@/components/AssignmentSheet'
import { Button } from '@/components/ui/button'
import { Toggle } from '@/components/ui/toggle'
import { useAvailableSeats, useSeats } from '@/hooks/queries'
import { errorMessage } from '@/lib/api'
import { formatDayTime } from '@/lib/time'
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
        <p className="mt-1 text-sm text-muted-foreground">1층 러닝랩 122석 · 시연용 배치</p>
      </div>
      <div className="flex flex-wrap gap-2" role="group" aria-label="좌석 조건">
        {SEAT_ATTRIBUTES.map(({ key, label, icon: Icon }) => (
          <Toggle
            key={key}
            variant="outline"
            className="h-11 bg-card aria-pressed:border-primary aria-pressed:bg-secondary aria-pressed:text-primary"
            pressed={Boolean(conditions[key])}
            onPressedChange={(pressed) => setConditions((previous) => ({ ...previous, [key]: pressed }))}
          >
            <Icon aria-hidden />{label}
          </Toggle>
        ))}
      </div>
      <section className="grid gap-2 rounded-2xl border bg-card p-4">
        <h2 className="text-base font-semibold">조건에 맞는 빈자리</h2>
        {suggestions.isError ? (
          <p role="alert" className="text-sm text-destructive">{errorMessage(suggestions.error)}</p>
        ) : suggestions.data ? (
          <>
            <p className="text-sm text-muted-foreground">
              {suggestions.data.matched_count}석
              {suggestions.data.status_updated_at && ` · ${formatDayTime(suggestions.data.status_updated_at)} 갱신`}
            </p>
            {suggestions.data.warning && <p className="text-sm text-warning-foreground">{suggestions.data.warning}</p>}
            <div className="flex flex-wrap gap-2">
              {suggestions.data.seats.map((seat) => (
                <Button key={seat.seat_no} variant="secondary" className="h-11" onClick={() => setSelected(seat)}>
                  <Armchair aria-hidden />{seat.seat_no}
                </Button>
              ))}
            </div>
          </>
        ) : <p role="status" className="text-sm text-muted-foreground">빈자리를 찾는 중입니다.</p>}
      </section>

      {map.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(map.error)}</p>}
      {map.isPending && <p role="status" className="text-sm text-muted-foreground">배치도를 불러오는 중입니다.</p>}
      {map.data && (
        <p className="text-xs text-muted-foreground">
          {isFiltered ? '조건에 맞는 빈자리만 선택할 수 있습니다.' : '테두리가 있는 빈자리를 선택할 수 있습니다.'}
        </p>
      )}
      {map.data && (
        <ul className="flex flex-wrap gap-3 text-xs text-muted-foreground" aria-label="좌석 표시">
          <li className="flex items-center gap-1.5"><span aria-hidden className="size-4 rounded border-2 border-primary bg-card" />빈자리</li>
          <li className="flex items-center gap-1.5"><span aria-hidden className="size-4 rounded bg-muted" />이용 중·현황 없음</li>
          <li className="flex items-center gap-1.5"><span aria-hidden className="size-4 rounded border border-dashed border-muted-foreground" />사용 중지</li>
        </ul>
      )}
      {zones.map((zone) => {
        const zoneSeats = seats.filter((seat) => seat.zone === zone)
        const columns = Math.max(...zoneSeats.map((seat) => seat.col))
        return (
          <section key={zone} className="grid gap-3 rounded-2xl border bg-card p-4">
            <h2 className="font-semibold">{zone}존</h2>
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
