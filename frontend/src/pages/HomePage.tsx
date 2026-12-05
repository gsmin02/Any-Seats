import { ArrowRight, Clock3, LayoutGrid } from 'lucide-react'
import { Link } from 'react-router'

import { Button } from '@/components/ui/button'
import { useMyUsage, useOpeningHours, useSeats } from '@/hooks/queries'
import { useServerNow } from '@/hooks/use-server-now'
import { errorMessage } from '@/lib/api'
import { useStudent } from '@/lib/student'
import { formatClosing, formatDayTime, formatRemaining } from '@/lib/time'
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

  return (
    <div className="grid gap-4">
      <section className="grid gap-4 rounded-2xl bg-brand-deep p-5 text-white">
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-sm font-medium text-white/80">1층 일반열람실</h1>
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
            <p className="text-3xl font-bold tracking-tight">{formatClosing(opening.closes_at, Date.parse(opening.server_now))}까지 운영</p>
          ) : opening?.next_opens_at ? (
            <p className="text-3xl font-bold tracking-tight">{formatDayTime(opening.next_opens_at)} 개방</p>
          ) : (
            <p role="status" className="text-sm">운영 시간을 불러오는 중입니다.</p>
          )}
          {opening && <p className="mt-2 text-sm text-white/80">{hoursNote(opening)}</p>}
        </div>
      </section>

      <section className="grid gap-3 rounded-2xl border bg-card p-5">
        <h2 className="flex items-center gap-2 text-base font-semibold">
          <LayoutGrid className="size-4 text-primary" aria-hidden /> 잔여석
        </h2>
        {seats.isError ? (
          <p role="alert" className="text-sm text-destructive">{errorMessage(seats.error)}</p>
        ) : status ? (
          <div>
            <p className="font-medium text-muted-foreground">
              <strong className="text-3xl font-bold text-primary">{status.summary.available}</strong>
              {' / '}{status.summary.total}석
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {status.status_updated_at ? `${formatDayTime(status.status_updated_at)} 갱신` : '갱신 기록 없음'}
            </p>
            {status.stale && <p className="mt-1 text-sm text-warning-foreground">좌석 현황이 오래되었습니다.</p>}
          </div>
        ) : (
          <p role="status" className="text-sm text-muted-foreground">좌석을 불러오는 중입니다.</p>
        )}
        <Button asChild className="h-11 justify-between">
          <Link to="/map">배치도에서 빈자리 찾기 <ArrowRight aria-hidden /></Link>
        </Button>
      </section>

      <section className="rounded-2xl border bg-card p-5">
        <h2 className="flex items-center gap-2 text-base font-semibold">
          <Clock3 className="size-4 text-primary" aria-hidden /> 내 이용
        </h2>
        {usageQuery.isError ? (
          <p role="alert" className="mt-2 text-sm text-destructive">{errorMessage(usageQuery.error)}</p>
        ) : usage ? (
          <Link to="/me" className="mt-2 flex min-h-11 items-center justify-between gap-2">
            <span>{usage.seat_no}석 남은 시간</span>
            <strong className="text-xl tabular-nums text-primary">{formatRemaining(Date.parse(usage.ends_at) - now)}</strong>
          </Link>
        ) : (
          <p className="mt-2 text-sm text-muted-foreground">
            {student ? (usageQuery.isPending ? '이용 기록을 불러오는 중입니다.' : '이용 중인 좌석이 없습니다.') : '상단에서 학번과 이름을 입력하면 이용 시간을 볼 수 있습니다.'}
          </p>
        )}
      </section>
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
