import { Armchair, UserRound } from 'lucide-react'
import { type FormEvent, useState } from 'react'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { StudentFields } from '@/components/StudentSheet'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { useAvailableSeats, useOpeningHours, useRegisterUsage, useSeats } from '@/hooks/queries'
import { ApiError, errorMessage, serverNow } from '@/lib/api'
import { SEAT_ATTRIBUTES } from '@/lib/seat-attributes'
import { saveStudent, useStudent, validateStudent } from '@/lib/student'
import { formatClosing, formatDayTime, formatHm } from '@/lib/time'
import type { Seat, SeatConditions } from '@/lib/types'

const USAGE_HOURS = 4

/** 좌석이 가진 속성만 조건으로 삼는다. 같은 조건의 다른 빈자리를 추천할 때 쓴다. */
function conditionsOf(seat: Seat): SeatConditions {
  return Object.fromEntries(SEAT_ATTRIBUTES.filter(({ key }) => seat[key]).map(({ key }) => [key, true]))
}

export function AssignmentSheet({ seat: initialSeat, onClose }: { seat: Seat; onClose: () => void }) {
  const student = useStudent()
  const register = useRegisterUsage()
  const [seat, setSeat] = useState(initialSeat)
  const [studentNo, setStudentNo] = useState(student?.studentNo ?? '')
  const [name, setName] = useState(student?.name ?? '')
  const [error, setError] = useState<unknown>(null)
  const [showSchoolApp, setShowSchoolApp] = useState(false)
  const map = useSeats()
  const latest = map.data?.seats.find((candidate) => candidate.seat_no === seat.seat_no)
  const takenNow = latest?.status === 'occupied'
  const alternatives = useAvailableSeats(conditionsOf(seat)).data?.seats.filter(
    (candidate) => candidate.seat_no !== seat.seat_no,
  )
  const closesAt = useOpeningHours().data?.closes_at
  const minutesLeft = closesAt ? Math.ceil((Date.parse(closesAt) - serverNow()) / 60_000) : null
  const shortened = minutesLeft !== null && minutesLeft < USAGE_HOURS * 60

  function switchSeat(next: Seat) {
    setSeat(next)
    setError(null)
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    const identity = student ?? { studentNo, name: name.trim() }
    const problem = validateStudent(identity.studentNo, identity.name)
    setError(problem)
    if (problem) return

    try {
      const result = await register.mutateAsync({ ...identity, seatNo: seat.seat_no })
      if (!student) {
        saveStudent(identity)
        toast.success(`${seat.seat_no}번 배정을 기록했습니다`, { description: `${formatDayTime(result.usage.ends_at)} 종료 예정` })
      }
      onClose()
    } catch (requestError) {
      setError(requestError)
    }
  }

  const code = error instanceof ApiError ? error.code : null
  const suggested =
    code === 'SEAT_ALREADY_ASSIGNED' && Array.isArray((error as ApiError).details.alternatives)
      ? ((error as ApiError).details.alternatives as string[])
      : null

  return (
    <Sheet open onOpenChange={(open) => { if (!open && !register.isPending) onClose() }}>
      <SheetContent side="bottom" className="mx-auto max-h-[85dvh] max-w-[430px] overflow-y-auto rounded-t-2xl">
        <SheetHeader>
          <SheetTitle>{seat.seat_no}번</SheetTitle>
          <SheetDescription>학교 앱에서 배정한 뒤 ‘배정 완료’를 눌러 주세요.</SheetDescription>
        </SheetHeader>
        <form className="grid gap-4 px-4 pb-6" onSubmit={(event) => void submit(event)}>
          <ul className="flex flex-wrap gap-2 text-sm text-muted-foreground">
            {SEAT_ATTRIBUTES.filter(({ key }) => seat[key]).map(({ key, label, icon: Icon }) => (
              <li key={key} className="flex items-center gap-1 rounded-md bg-secondary px-2 py-1">
                <Icon className="size-4" aria-hidden />{label}
              </li>
            ))}
          </ul>
          {takenNow && (
            <div className="grid gap-2 rounded-lg bg-warning p-3 text-sm text-warning-foreground">
              <p>
                {map.data?.status_updated_at ? `${formatHm(map.data.status_updated_at)} 현황 기준 ` : '최근 현황 기준 '}
                이용 중인 좌석입니다. 다른 빈자리를 골라 주세요.
              </p>
              <SeatChoices seats={alternatives?.map((candidate) => candidate.seat_no)} onPick={switchSeat} all={map.data?.seats} />
            </div>
          )}
          {shortened && closesAt && (
            <p className="rounded-lg bg-secondary p-3 text-sm">
              폐관 시각 {formatClosing(closesAt, serverNow())}까지 약 {Math.max(minutesLeft ?? 0, 0)}분만 이용합니다.
            </p>
          )}
          {student ? (
            <dl className="flex items-center justify-between gap-2 rounded-lg border px-3 py-2.5 text-sm">
              <dt className="flex items-center gap-1.5 text-muted-foreground"><UserRound className="size-4" aria-hidden />이용자</dt>
              <dd className="font-medium">{student.name} · <span className="tabular-nums">{student.studentNo}</span></dd>
            </dl>
          ) : (
            <StudentFields studentNo={studentNo} name={name} onStudentNoChange={setStudentNo} onNameChange={setName} />
          )}
          {error !== null && (
            <div role="alert" className="grid gap-2 rounded-lg bg-warning p-3 text-sm text-warning-foreground">
              <p>{typeof error === 'string' ? error : errorMessage(error)}</p>
              {code === 'ACTIVE_USAGE_EXISTS' && (
                <Button asChild variant="outline" className="h-11 justify-self-start bg-card">
                  <Link to="/me" onClick={onClose}>내 이용에서 확인</Link>
                </Button>
              )}
              {suggested && <SeatChoices seats={suggested} onPick={switchSeat} all={map.data?.seats} />}
            </div>
          )}
          <p id="school-app-guidance" hidden={!showSchoolApp} className="rounded-lg bg-secondary p-3 text-sm">
            헤이영 캠퍼스 또는 인덕대학교도서관 앱에서 {seat.seat_no}번 좌석을 배정해 주세요.
          </p>
          <div className="grid grid-cols-[2fr_3fr] gap-2">
            <Button
              type="button"
              variant="outline"
              className="h-12"
              aria-expanded={showSchoolApp}
              aria-controls="school-app-guidance"
              onClick={() => setShowSchoolApp((visible) => !visible)}
            >
              학교 앱 열기
            </Button>
            <Button type="submit" className="h-12" disabled={register.isPending}>
              {register.isPending ? '기록 중…' : '배정 완료'}
            </Button>
          </div>
        </form>
      </SheetContent>
    </Sheet>
  )
}

/** 다른 빈자리 추천 버튼. 누르면 시트의 좌석을 바꾼다. */
function SeatChoices({ seats, all, onPick }: { seats?: string[]; all?: Seat[]; onPick: (seat: Seat) => void }) {
  if (seats === undefined) return <p role="status">다른 빈자리를 찾는 중…</p>
  const choices = seats
    .map((seatNo) => all?.find((candidate) => candidate.seat_no === seatNo))
    .filter((candidate): candidate is Seat => candidate !== undefined)
  if (choices.length === 0) return <p>같은 조건의 빈자리가 없습니다. 배치도에서 골라 주세요.</p>
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label="다른 빈자리">
      {choices.map((candidate) => (
        <Button key={candidate.seat_no} type="button" variant="outline" className="h-11 bg-card" onClick={() => onPick(candidate)}>
          <Armchair aria-hidden />{candidate.seat_no}번으로 바꾸기
        </Button>
      ))}
    </div>
  )
}
