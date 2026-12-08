import { ArrowRight, Armchair, ChevronRight, Clock3, LayoutGrid } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { StudentSheet } from '@/components/StudentSheet'
import { Button } from '@/components/ui/button'
import { useMyUsage, useOpeningHours, useSeats } from '@/hooks/queries'
import { useServerNow } from '@/hooks/use-server-now'
import { errorMessage, serverNow } from '@/lib/api'
import { useStudent } from '@/lib/student'
import { formatClosing, formatDayTime, formatHm, formatRemaining } from '@/lib/time'
import type { OpeningHoursResponse } from '@/lib/types'

export function HomePage() {
  const student = useStudent()
  const hours = useOpeningHours()
  const seats = useSeats()
  const usageQuery = useMyUsage(student?.studentNo)
  const now = useServerNow()
  const opening = hours.data
  const status = seats.data
  const usage = usageQuery.data?.usage
  const [studentOpen, setStudentOpen] = useState(false)

  return (
    <div className="grid gap-4">
      <section className="grid gap-4 rounded-2xl bg-brand-deep p-5 text-white">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-sm font-medium text-white/80">1층 아이리스 플랫폼</h1>
          {opening && (
            <div className="flex gap-1.5" aria-label="운영 상태">
              <span
                className={`rounded-full px-2.5 py-1 text-xs font-semibold ${opening.mode === 'exam' ? 'bg-white text-brand-deep' : 'bg-white/15'}`}
              >
                {opening.mode === 'exam' ? '시험기간 24시간 개방' : '평시'}
              </span>
              <span className="rounded-full bg-white/15 px-2.5 py-1 text-xs font-semibold">
                {opening.is_open ? '운영 중' : '운영 종료'}
              </span>
            </div>
          )}
        </div>
        <div>
          {hours.isError ? (
            <p role="alert" className="text-sm">{errorMessage(hours.error)}</p>
          ) : opening?.closes_at ? (
            <p className="text-3xl font-bold tracking-tight">{formatClosing(opening.closes_at, serverNow())}까지 운영</p>
          ) : opening?.next_opens_at ? (
            <p className="text-3xl font-bold tracking-tight">{formatDayTime(opening.next_opens_at)} 개방</p>
          ) : (
            <p role="status" className="text-sm">불러오는 중…</p>
          )}
          {opening && <p className="mt-2 text-sm text-white/80">{hoursNote(opening)}</p>}
        </div>
      </section>

      <section className="grid gap-3 rounded-2xl border bg-card p-5" aria-labelledby="home-seats-title">
        <div className="flex items-center justify-between gap-2">
          <h2 id="home-seats-title" className="flex items-center gap-2 text-base font-semibold">
            <LayoutGrid className="size-4 text-primary" aria-hidden /> 잔여석
          </h2>
          {status && (
            <span className="text-xs text-muted-foreground">
              {status.status_updated_at ? `${formatHm(status.status_updated_at)} 갱신` : '갱신 기록 없음'}
            </span>
          )}
        </div>
        {seats.isError ? (
          <p role="alert" className="text-sm text-destructive">{errorMessage(seats.error)}</p>
        ) : status ? (
          <SeatGauge available={status.summary.available} total={status.summary.total} stale={status.stale} />
        ) : (
          <p role="status" className="text-sm text-muted-foreground">불러오는 중…</p>
        )}
        <Button asChild className="h-11 justify-between">
          <Link to="/map">빈자리 찾기 <ArrowRight aria-hidden /></Link>
        </Button>
      </section>

      <section className="grid gap-2 rounded-2xl border bg-card p-5" aria-labelledby="home-usage-title">
        <h2 id="home-usage-title" className="flex items-center gap-2 text-base font-semibold">
          <Clock3 className="size-4 text-primary" aria-hidden /> 내 이용
        </h2>
        {!student ? (
          <div className="flex items-center justify-between gap-3">
            <p className="text-sm text-muted-foreground">학번을 입력하면 이용 시간을 볼 수 있습니다.</p>
            <Button variant="outline" className="h-11 shrink-0" onClick={() => setStudentOpen(true)}>학번 입력</Button>
          </div>
        ) : usageQuery.isError ? (
          <p role="alert" className="text-sm text-destructive">{errorMessage(usageQuery.error)}</p>
        ) : usage ? (
          <Link
            to="/me"
            className="-mx-2 flex min-h-14 items-center gap-3 rounded-xl px-2 transition-colors hover:bg-secondary"
            aria-label={`${usage.seat_no}번 이용 중, 남은 시간 ${formatRemaining(Date.parse(usage.ends_at) - now)}`}
          >
            <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-secondary text-primary">
              <Armchair className="size-5" aria-hidden />
            </span>
            <span className="grid flex-1">
              <span className="font-semibold">{usage.seat_no}번</span>
              <span className="text-xs text-muted-foreground">{formatClosing(usage.ends_at, now)} 종료 예정</span>
            </span>
            <strong className="text-xl tabular-nums text-primary">{formatRemaining(Date.parse(usage.ends_at) - now)}</strong>
            <ChevronRight className="size-5 text-muted-foreground" aria-hidden />
          </Link>
        ) : (
          <p className="text-sm text-muted-foreground">
            {usageQuery.isPending ? '불러오는 중…' : '이용 중인 좌석이 없습니다.'}
          </p>
        )}
      </section>
      <StudentSheet open={studentOpen} onOpenChange={setStudentOpen} />
    </div>
  )
}

/** 잔여석 수와 이용률 진행 바. 이용률로 혼잡도를 세 단계로 보여 준다. */
function SeatGauge({ available, total, stale }: { available: number; total: number; stale: boolean }) {
  const usedPercent = total ? Math.round(((total - available) / total) * 100) : 0
  const level = usedPercent >= 80 ? '혼잡' : usedPercent >= 50 ? '보통' : '여유'
  return (
    <div className="grid gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <p className="font-medium text-muted-foreground">
          <strong className="text-3xl font-bold text-primary">{available}</strong>
          {' / '}{total}석
        </p>
        <p className="text-sm font-medium text-muted-foreground">이용률 {usedPercent}% · {level}</p>
      </div>
      <div
        role="progressbar"
        aria-label="이용률"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={usedPercent}
        className="h-2 overflow-hidden rounded-full bg-muted"
      >
        <div
          className={`h-full rounded-full ${level === '혼잡' ? 'bg-warning-foreground' : 'bg-primary'}`}
          style={{ width: `${usedPercent}%` }}
        />
      </div>
      {stale && <p className="text-sm text-warning-foreground">좌석 현황이 오래되었습니다.</p>}
    </div>
  )
}

/** 운영 시간 보조 문구: 시험기간이면 연속 개방 구간, 평시면 평소 시간과 다음 시험기간. */
function hoursNote(opening: OpeningHoursResponse): string {
  const regular = `평시 ${opening.regular_hours.open}~${opening.regular_hours.close}`
  const [period] = opening.exam_periods
  if (!period) return regular
  const span = `${formatDayTime(period.starts_at)}~${formatDayTime(period.ends_at)}`
  return opening.mode === 'exam' ? `시험기간 ${span} 연속 개방` : `${regular} · 다음 시험기간 ${span}`
}
