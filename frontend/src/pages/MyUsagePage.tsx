import { useState } from 'react'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { StudentSheet } from '@/components/StudentSheet'
import { Button } from '@/components/ui/button'
import { useExtendUsage, useMyUsage, useReturnUsage } from '@/hooks/queries'
import { useServerNow } from '@/hooks/use-server-now'
import { errorMessage } from '@/lib/api'
import { useStudent } from '@/lib/student'
import { formatDayTime, formatRemaining } from '@/lib/time'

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
        <section className="grid gap-3 rounded-2xl border bg-card p-5">
          <p>이용 기록을 찾으려면 학번과 이름을 입력해 주세요.</p>
          <Button className="h-11" onClick={() => setStudentSheetOpen(true)}>학번·이름 입력</Button>
          <StudentSheet open={studentSheetOpen} onOpenChange={setStudentSheetOpen} />
        </section>
      ) : query.isError ? (
        <p role="alert" className="text-sm text-destructive">{errorMessage(query.error)}</p>
      ) : query.isPending ? (
        <p role="status" className="text-sm text-muted-foreground">이용 기록을 불러오는 중입니다.</p>
      ) : !usage ? (
        <section className="grid gap-3 rounded-2xl border bg-card p-5">
          <p>이용 중인 좌석이 없습니다.</p>
          <Button asChild className="h-11"><Link to="/map">배치도에서 빈자리 찾기</Link></Button>
        </section>
      ) : (
        <section className="grid gap-4 rounded-2xl border bg-card p-5">
          <h2 className="text-xl font-semibold">{usage.seat_no}석</h2>
          <div className="rounded-xl bg-secondary p-4">
            <p className="text-sm font-medium text-muted-foreground">남은 시간</p>
            <p className="text-4xl font-bold tabular-nums text-primary">{formatRemaining(remaining)}</p>
          </div>
          <dl className="grid gap-2 text-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">종료 예정</dt>
              <dd>{formatDayTime(usage.ends_at)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">연장 기록</dt>
              <dd>{usage.extension_count}회</dd>
            </div>
          </dl>
          <p className="text-sm text-muted-foreground">학교 좌석 앱에서 연장하거나 반납한 뒤 아래 버튼을 눌러 주세요.</p>
          {actionError?.usageId === usage.id && (
            <p role="alert" className="rounded-lg bg-warning p-3 text-sm text-warning-foreground">{actionError.message}</p>
          )}
          <div className="grid grid-cols-2 gap-2">
            <Button className="h-11" disabled={isSaving || remaining <= 0} onClick={() => void recordAction('extend', usage.id)}>
              연장 완료
            </Button>
            <Button className="h-11" variant="outline" disabled={isSaving || remaining <= 0} onClick={() => void recordAction('return', usage.id)}>
              반납 완료
            </Button>
          </div>
        </section>
      )}
    </div>
  )
}
