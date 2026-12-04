import { Armchair, PanelsTopLeft, Plug, Sun } from 'lucide-react'
import { type FormEvent, useState } from 'react'
import { toast } from 'sonner'

import { StudentFields } from '@/components/StudentSheet'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Toggle } from '@/components/ui/toggle'
import { useAvailableSeats, useRegisterUsage, useSeats } from '@/hooks/queries'
import { errorMessage } from '@/lib/api'
import { saveStudent, useStudent, validateStudent } from '@/lib/student'
import { formatDayTime } from '@/lib/time'
import type { Seat, SeatConditions, SeatStatus } from '@/lib/types'

const ATTRIBUTES = [
  { key: 'window', label: '창가', icon: Sun },
  { key: 'outlet', label: '콘센트', icon: Plug },
  { key: 'partition', label: '칸막이', icon: PanelsTopLeft },
] as const

const STATUS_LABEL: Record<SeatStatus, string> = {
  available: '빈자리',
  occupied: '이용 중',
  unknown: '현황 없음',
  disabled: '사용 중지',
}

function AssignmentSheet({ seat, onClose }: { seat: Seat; onClose: () => void }) {
  const student = useStudent()
  const register = useRegisterUsage()
  const [studentNo, setStudentNo] = useState(student?.studentNo ?? '')
  const [name, setName] = useState(student?.name ?? '')
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    const identity = student ?? { studentNo, name: name.trim() }
    const problem = validateStudent(identity.studentNo, identity.name)
    setError(problem)
    if (problem) return

    try {
      const result = await register.mutateAsync({ ...identity, seatNo: seat.seat_no })
      if (!student) saveStudent(identity)
      toast.success(`${seat.seat_no}석 이용을 기록했습니다. 종료 예정 ${formatDayTime(result.usage.ends_at)}`)
      onClose()
    } catch (requestError) {
      setError(errorMessage(requestError))
    }
  }

  return (
    <Sheet open onOpenChange={(open) => { if (!open && !register.isPending) onClose() }}>
      <SheetContent side="bottom" className="mx-auto max-h-[85dvh] max-w-[430px] overflow-y-auto rounded-t-2xl">
        <SheetHeader>
          <SheetTitle>{seat.seat_no}석</SheetTitle>
          <SheetDescription>
            학교 좌석 앱에서 배정한 뒤 ‘배정 완료’를 눌러 주세요. 이용 시간과 알림이 이때부터 계산됩니다.
          </SheetDescription>
        </SheetHeader>
        <form className="grid gap-4 px-4 pb-6" onSubmit={(event) => void submit(event)}>
          <ul className="flex flex-wrap gap-2 text-sm text-muted-foreground">
            {ATTRIBUTES.filter(({ key }) => seat[key]).map(({ key, label, icon: Icon }) => (
              <li key={key} className="flex items-center gap-1 rounded-md bg-secondary px-2 py-1">
                <Icon className="size-4" aria-hidden />{label}
              </li>
            ))}
          </ul>
          {student ? (
            <p className="text-sm text-muted-foreground">{student.name}님의 이용으로 기록합니다.</p>
          ) : (
            <StudentFields studentNo={studentNo} name={name} onStudentNoChange={setStudentNo} onNameChange={setName} />
          )}
          {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          <Button type="submit" className="h-12" disabled={register.isPending}>
            {register.isPending ? '기록 중…' : '배정 완료'}
          </Button>
        </form>
      </SheetContent>
    </Sheet>
  )
}

export function MapPage() {
  const map = useSeats()
  const [conditions, setConditions] = useState<SeatConditions>({})
  const suggestions = useAvailableSeats(conditions)
  const [selected, setSelected] = useState<Seat | null>(null)
  const seats = map.data?.seats ?? []
  const zones = [...new Set(seats.map((seat) => seat.zone))]
  const isFiltered = ATTRIBUTES.some(({ key }) => conditions[key])

  return (
    <div className="grid gap-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">좌석 배치도</h1>
        <p className="mt-1 text-sm text-muted-foreground">1층 일반열람실 · 시연용 배치</p>
      </div>
      <div className="flex flex-wrap gap-2" role="group" aria-label="좌석 조건">
        {ATTRIBUTES.map(({ key, label, icon: Icon }) => (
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
          {isFiltered ? '조건에 맞는 빈자리만 선택할 수 있습니다.' : '초록색 빈자리를 선택할 수 있습니다.'}
        </p>
      )}
      {zones.map((zone) => {
        const zoneSeats = seats.filter((seat) => seat.zone === zone)
        const columns = Math.max(...zoneSeats.map((seat) => seat.col))
        return (
          <section key={zone} className="grid gap-3 rounded-2xl border bg-card p-4">
            <h2 className="font-semibold">{zone}존</h2>
            <div className="grid gap-1" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>
              {zoneSeats.map((seat) => {
                const matches = ATTRIBUTES.every(({ key }) => !conditions[key] || seat[key])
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
                    className={`flex min-h-11 items-center justify-center rounded-md text-xs font-semibold tabular-nums transition-colors ${selectable ? 'bg-secondary text-accent-foreground hover:bg-primary hover:text-primary-foreground' : 'bg-muted text-muted-foreground'} ${isFiltered && !selectable ? 'opacity-50' : ''}`}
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
