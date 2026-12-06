import { ChevronRight, FlaskConical } from 'lucide-react'
import { type FormEvent, useState } from 'react'
import { Link } from 'react-router'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { useHealth, useMoveClock, useMyUsage, useResetDemo } from '@/hooks/queries'
import { useServerNow } from '@/hooks/use-server-now'
import { errorMessage } from '@/lib/api'
import { useStudent } from '@/lib/student'
import { formatDayTime, formatHm, seoulDate } from '@/lib/time'
import type { ClockResponse } from '@/lib/types'

const STEPS = [
  { minutes: 10, label: '+10분' },
  { minutes: 30, label: '+30분' },
  { minutes: 60, label: '+1시간' },
]

/** 12월 5일 14:10:05. 서울은 시간 단위로만 어긋나므로 초는 UTC 값과 같다. */
function formatClock(ms: number): string {
  const date = new Date(ms)
  return `${formatDayTime(date.toISOString())}:${String(date.getUTCSeconds()).padStart(2, '0')}`
}

function describeMove(result: ClockResponse): string {
  const { ended, checkin_reminders: checkin, end_reminders: end } = result.tick
  const changes = [
    checkin && `입실 확인 알림 ${checkin}건`,
    end && `종료 예고 ${end}건`,
    ended && `종료 기록 ${ended}건`,
  ].filter(Boolean)
  const tail = changes.length ? ` ${changes.join(', ')}을 만들었습니다.` : ''
  return `시연 시계를 옮겼습니다(지금 ${formatDayTime(result.server_now)}).${tail}`
}

/** 시연 시계 조정과 시연 데이터 초기화(DEMO_MODE 전용, ADR 0026·0032). */
export function DemoTools() {
  const student = useStudent()
  const usage = useMyUsage(student?.studentNo).data?.usage
  const move = useMoveClock()
  const reset = useResetDemo()
  const now = useServerNow()
  const [target, setTarget] = useState('')
  const [confirmReset, setConfirmReset] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const busy = move.isPending || reset.isPending
  const error = move.error ?? reset.error

  async function moveTo(change: { advance_minutes: number } | { set_to: string }) {
    setMessage(null)
    reset.reset()
    try {
      setMessage(describeMove(await move.mutateAsync(change)))
    } catch {
      // 오류 문장은 아래 alert로 보여 준다.
    }
  }

  async function resetData() {
    setConfirmReset(false)
    setMessage(null)
    move.reset()
    try {
      await reset.mutateAsync()
      setMessage('시연 데이터를 지우고 시연 시계를 실제 시각으로 되돌렸습니다.')
    } catch {
      // 오류 문장은 아래 alert로 보여 준다.
    }
  }

  function submitTarget(event: FormEvent) {
    event.preventDefault()
    if (target) void moveTo({ set_to: `${target}:00+09:00` })
  }

  return (
    <div className="grid gap-4">
      <div className="rounded-xl bg-secondary p-4">
        <p className="text-sm font-medium text-muted-foreground">시연 시계(서울)</p>
        <p className="text-2xl font-bold tabular-nums text-brand-deep">
          {formatClock(now)}
        </p>
      </div>

      <div className="grid grid-cols-3 gap-2" role="group" aria-label="시연 시계 앞으로">
        {STEPS.map(({ minutes, label }) => (
          <Button key={minutes} variant="outline" className="h-11" disabled={busy} onClick={() => void moveTo({ advance_minutes: minutes })}>
            {label}
          </Button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-2">
        <Button variant="outline" className="h-11" disabled={busy} onClick={() => void moveTo({ set_to: `${seoulDate(now)}T14:00:00+09:00` })}>
          오늘 14:00으로
        </Button>
        <Button
          variant="outline"
          className="h-11"
          disabled={busy || !usage}
          onClick={() => usage && void moveTo({ set_to: new Date(Date.parse(usage.ends_at) - 30 * 60_000).toISOString() })}
        >
          종료 30분 전으로
        </Button>
      </div>
      {usage ? (
        <p className="text-xs text-muted-foreground">
          {usage.seat_no}석 종료 {formatHm(usage.ends_at)} 기준입니다.
        </p>
      ) : (
        <p className="text-xs text-muted-foreground">‘종료 30분 전으로’는 이 기기의 학생에게 이용 기록이 있을 때 쓸 수 있습니다.</p>
      )}

      <form className="grid gap-1.5" onSubmit={submitTarget}>
        <Label htmlFor="demo-clock-target">시각 지정(서울)</Label>
        <div className="flex gap-2">
          <Input
            id="demo-clock-target"
            type="datetime-local"
            className="h-11"
            value={target}
            onChange={(event) => setTarget(event.target.value)}
          />
          <Button type="submit" className="h-11" disabled={busy || !target}>이동</Button>
        </div>
      </form>

      {message && <p role="status" className="rounded-lg bg-secondary p-3 text-sm">{message}</p>}
      {error && <p role="alert" className="rounded-lg bg-warning p-3 text-sm text-warning-foreground">{errorMessage(error)}</p>}

      <div className="grid gap-2 border-t pt-4">
        <p className="text-sm text-muted-foreground">
          회원·이용 기록·알림·시험기간·챗봇 대화를 지우고 시연 시계를 실제 시각으로 되돌립니다.
        </p>
        {confirmReset ? (
          <div className="grid grid-cols-2 gap-2">
            <Button variant="outline" className="h-11" onClick={() => setConfirmReset(false)}>취소</Button>
            <Button variant="destructive" className="h-11" disabled={busy} onClick={() => void resetData()}>초기화 확인</Button>
          </div>
        ) : (
          <Button variant="destructive" className="h-11" disabled={busy} onClick={() => setConfirmReset(true)}>
            시연 데이터 초기화
          </Button>
        )}
      </div>
    </div>
  )
}

/** DEMO_MODE 표시 띠. 누르면 시연 도구를 연다. DEMO_MODE가 아니면 그리지 않는다. */
export function DemoModeBar() {
  const health = useHealth()
  const now = useServerNow()
  const [open, setOpen] = useState(false)
  if (!health.data?.demo_mode) return null

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="sticky top-14 z-20 flex min-h-11 w-full items-center justify-between gap-2 border-b bg-warning px-4 text-sm text-warning-foreground"
        aria-label={`시연 모드, 시연 시계 ${formatHm(new Date(now).toISOString())}, 시연 도구 열기`}
      >
        <span className="flex items-center gap-1.5 font-semibold">
          <FlaskConical className="size-4" aria-hidden />
          시연 모드 · <span className="tabular-nums">{formatHm(new Date(now).toISOString())}</span>
        </span>
        <span className="flex items-center gap-0.5">시연 도구<ChevronRight className="size-4" aria-hidden /></span>
      </button>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="bottom" className="mx-auto max-h-[85dvh] max-w-[430px] overflow-y-auto rounded-t-2xl">
          <SheetHeader>
            <SheetTitle>시연 도구</SheetTitle>
            <SheetDescription>DEMO_MODE에서만 보입니다. 옮긴 시각으로 알림과 종료 기록을 바로 계산합니다.</SheetDescription>
          </SheetHeader>
          <div className="grid gap-4 px-4 pb-6">
            <DemoTools />
            <Button asChild variant="link" className="h-11 justify-self-start px-0">
              <Link to="/admin" onClick={() => setOpen(false)}>관리자 화면에서 시험기간 등록 <ChevronRight aria-hidden /></Link>
            </Button>
          </div>
        </SheetContent>
      </Sheet>
    </>
  )
}
