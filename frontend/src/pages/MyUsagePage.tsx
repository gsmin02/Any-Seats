import { useState } from 'react'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { StudentSheet } from '@/components/StudentSheet'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useExtendUsage, useMyUsage, useReturnUsage } from '@/hooks/queries'
import { useServerNow } from '@/hooks/use-server-now'
import { errorMessage } from '@/lib/api'
import { useStudent } from '@/lib/student'
import { formatDayTime, formatRemaining } from '@/lib/time'

/** 연장 최대 횟수(시연 기준안, ADR 0003). 배정 시트의 1회 이용 시간처럼 화면 표시에만 쓴다. */
const MAX_EXTENSIONS = 2

export function MyUsagePage() {
  const student = useStudent()
  const query = useMyUsage(student?.studentNo)
  const extend = useExtendUsage(student?.studentNo)
  const returnUsage = useReturnUsage(student?.studentNo)
  const now = useServerNow()
  const [studentSheetOpen, setStudentSheetOpen] = useState(false)
  const usage = query.data?.usage
  const [actionError, setActionError] = useState<{ usageId: number; message: string } | null>(null)
  const isSaving = extend.isPending || returnUsage.isPending
  const remaining = usage ? Date.parse(usage.ends_at) - now : 0

  async function recordAction(action: 'extend' | 'return', usageId: number) {
    setActionError(null)
    try {
      if (action === 'extend') {
        const result = await extend.mutateAsync(usageId)
        toast.success(`새 종료 시각은 ${formatDayTime(result.usage.ends_at)}입니다.`)
      } else {
        await returnUsage.mutateAsync(usageId)
        toast.success('반납을 기록했습니다.')
      }
    } catch (error) {
      setActionError({ usageId, message: errorMessage(error) })
    }
  }

  return (
    <div className="grid gap-4">
      <h1 className="text-2xl font-bold tracking-tight">내 이용</h1>
      {!student ? (
        <section className="grid justify-items-center gap-3 rounded-2xl border bg-card px-5 py-8 text-center">
          <p className="text-sm text-muted-foreground">학번을 입력하면 이용 기록을 볼 수 있습니다.</p>
          <Button className="h-11 px-6" onClick={() => setStudentSheetOpen(true)}>학번 입력</Button>
          <StudentSheet open={studentSheetOpen} onOpenChange={setStudentSheetOpen} />
        </section>
      ) : query.isError ? (
        <p role="alert" className="text-sm text-destructive">{errorMessage(query.error)}</p>
      ) : query.isPending ? (
        <p role="status" className="text-sm text-muted-foreground">불러오는 중…</p>
      ) : !usage ? (
        <section className="grid justify-items-center gap-3 rounded-2xl border bg-card px-5 py-8 text-center">
          <p className="text-sm text-muted-foreground">이용 중인 좌석이 없습니다.</p>
          <Button asChild className="h-11 px-6"><Link to="/map">빈자리 찾기</Link></Button>
        </section>
      ) : (
        <section className="grid gap-4 rounded-2xl border bg-card p-5" aria-labelledby="my-seat-title">
          <div className="flex items-center justify-between gap-2">
            <h2 id="my-seat-title" className="text-xl font-bold">{usage.seat_no}석</h2>
            <Badge className="h-6 px-2.5">이용 중</Badge>
          </div>
          <div className="grid justify-items-center gap-1 rounded-xl bg-secondary py-5">
            <p className="text-sm font-medium text-muted-foreground">남은 시간</p>
            <p className="text-5xl font-bold tracking-tight tabular-nums text-primary">{formatRemaining(remaining)}</p>
          </div>
          <dl className="grid gap-2.5 text-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">종료 예정</dt>
              <dd className="font-medium tabular-nums">{formatDayTime(usage.ends_at)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">연장 횟수</dt>
              <dd className="font-medium tabular-nums">{usage.extension_count} / {MAX_EXTENSIONS}회</dd>
            </div>
          </dl>
          {actionError?.usageId === usage.id && (
            <p role="alert" className="rounded-lg bg-warning p-3 text-sm text-warning-foreground">{actionError.message}</p>
          )}
          <div className="grid gap-2 border-t pt-4">
            <div className="grid grid-cols-2 gap-2">
              <Button className="h-12" disabled={isSaving || remaining <= 0} onClick={() => void recordAction('extend', usage.id)}>
                연장 완료
              </Button>
              <Button className="h-12" variant="outline" disabled={isSaving || remaining <= 0} onClick={() => void recordAction('return', usage.id)}>
                반납 완료
              </Button>
            </div>
            <p className="text-center text-xs text-muted-foreground">학교 앱에서 연장·반납 후 기록해 주세요.</p>
          </div>
        </section>
      )}
    </div>
  )
}
