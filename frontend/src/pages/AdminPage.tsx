import { useQueryClient } from '@tanstack/react-query'
import { CalendarRange, KeyRound, LayoutGrid, Trash2 } from 'lucide-react'
import { type FormEvent, useState } from 'react'
import { Link } from 'react-router'

import { DemoTools } from '@/components/DemoTools'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useDeleteExamPeriod, useExamPeriods, useHealth, useRegisterExamPeriod, useSeats } from '@/hooks/queries'
import { ApiError, errorMessage, serverNow } from '@/lib/api'
import { formatDayTime, seoulDate } from '@/lib/time'

const TOKEN_KEY = 'anyseats.admin-token'

function loadToken(): string {
  try {
    return sessionStorage.getItem(TOKEN_KEY) ?? ''
  } catch {
    return ''
  }
}

function storeToken(token: string) {
  try {
    sessionStorage.setItem(TOKEN_KEY, token)
  } catch {
    // 저장하지 못해도 이번 화면 동안은 쓴다.
  }
}

export function AdminPage() {
  const [token, setToken] = useState(loadToken)
  const demo = useHealth().data?.demo_mode
  const client = useQueryClient()

  function saveToken(value: string) {
    storeToken(value)
    client.removeQueries({ queryKey: ['admin'] })
    setToken(value)
  }

  return (
    <div className="grid gap-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">관리자</h1>
        <p className="mt-1 text-sm text-muted-foreground">시험기간 등록, 좌석 현황, 시연 도구</p>
      </div>
      <TokenSection token={token} onSave={saveToken} />
      <ExamPeriodSection token={token} onInvalidToken={() => saveToken('')} />
      <SeatStatusSection />
      {demo && (
        <section className="grid gap-3 rounded-2xl border bg-card p-5" aria-labelledby="demo-tools-title">
          <h2 id="demo-tools-title" className="text-base font-semibold">시연 도구</h2>
          <DemoTools />
        </section>
      )}
    </div>
  )
}

function TokenSection({ token, onSave }: { token: string; onSave: (token: string) => void }) {
  const [editing, setEditing] = useState(!token)
  const [value, setValue] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!value.trim()) return
    onSave(value.trim())
    setValue('')
    setEditing(false)
  }

  return (
    <section className="grid gap-3 rounded-2xl border bg-card p-5" aria-labelledby="admin-token-title">
      <h2 id="admin-token-title" className="flex items-center gap-2 text-base font-semibold">
        <KeyRound className="size-4 text-primary" aria-hidden /> 관리자 토큰
      </h2>
      {token && !editing ? (
        <div className="flex items-center justify-between gap-2">
          <p className="text-sm text-muted-foreground">이 탭에 토큰을 저장했습니다.</p>
          <Button variant="outline" className="h-11" onClick={() => setEditing(true)}>바꾸기</Button>
        </div>
      ) : (
        <form className="grid gap-1.5" onSubmit={submit}>
          <Label htmlFor="admin-token">ADMIN_TOKEN</Label>
          <div className="flex gap-2">
            <Input
              id="admin-token"
              type="password"
              autoComplete="off"
              className="h-11"
              value={value}
              onChange={(event) => setValue(event.target.value)}
            />
            <Button type="submit" className="h-11" disabled={!value.trim()}>저장</Button>
          </div>
          <p className="text-xs text-muted-foreground">서버의 ADMIN_TOKEN 값입니다. 시연용 보호 장치이며 이 탭을 닫으면 지워집니다.</p>
        </form>
      )}
    </section>
  )
}

function ExamPeriodSection({ token, onInvalidToken }: { token: string; onInvalidToken: () => void }) {
  const periods = useExamPeriods(token)
  const register = useRegisterExamPeriod(token)
  const remove = useDeleteExamPeriod(token)
  // 손대기 전에는 서버(시연) 시계 기준 오늘부터 닷새를 기본값으로 보여 준다.
  // 응답을 받을 때마다 serverNow()가 서버 시각에 맞춰지므로 렌더할 때 계산한다.
  const [startInput, setStartDate] = useState('')
  const [endInput, setEndDate] = useState('')
  const startDate = startInput || seoulDate(serverNow())
  const endDate = endInput || seoulDate(serverNow(), 4)
  const [note, setNote] = useState('')
  const [confirmId, setConfirmId] = useState<number | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const error = register.error ?? remove.error ?? periods.error
  const unauthorized = error instanceof ApiError && error.status === 401

  async function submit(event: FormEvent) {
    event.preventDefault()
    setMessage(null)
    remove.reset()
    try {
      const { exam_period: period } = await register.mutateAsync({ startDate, endDate, note: note.trim() })
      setNote('')
      setMessage(`${formatDayTime(period.starts_at)}~${formatDayTime(period.ends_at)}을 시험기간으로 등록했습니다.`)
    } catch {
      // 오류 문장은 아래 alert로 보여 준다.
    }
  }

  async function confirmDelete(periodId: number) {
    setConfirmId(null)
    setMessage(null)
    register.reset()
    try {
      await remove.mutateAsync(periodId)
      setMessage('시험기간을 지웠습니다.')
    } catch {
      // 오류 문장은 아래 alert로 보여 준다.
    }
  }

  return (
    <section className="grid gap-3 rounded-2xl border bg-card p-5" aria-labelledby="exam-periods-title">
      <h2 id="exam-periods-title" className="flex items-center gap-2 text-base font-semibold">
        <CalendarRange className="size-4 text-primary" aria-hidden /> 시험기간
      </h2>
      {!token ? (
        <p className="text-sm text-muted-foreground">관리자 토큰을 저장하면 시험기간을 등록하고 볼 수 있습니다.</p>
      ) : (
        <>
          {periods.isPending && <p role="status" className="text-sm text-muted-foreground">시험기간을 불러오는 중입니다.</p>}
          {periods.data?.exam_periods.length === 0 && (
            <p className="text-sm text-muted-foreground">등록된 시험기간이 없습니다. 지금은 평시 07:00~22:00으로 계산합니다.</p>
          )}
          {periods.data && periods.data.exam_periods.length > 0 && (
            <ul className="grid gap-2" aria-label="등록된 시험기간">
              {periods.data.exam_periods.map((period) => (
                <li key={period.id} className="grid gap-2 rounded-xl bg-secondary p-3">
                  <div>
                    <p className="text-sm font-semibold">{formatDayTime(period.starts_at)} ~ {formatDayTime(period.ends_at)}</p>
                    {period.note && <p className="text-xs text-muted-foreground">{period.note}</p>}
                  </div>
                  {confirmId === period.id ? (
                    <div className="grid grid-cols-2 gap-2">
                      <Button variant="outline" className="h-11" onClick={() => setConfirmId(null)}>취소</Button>
                      <Button variant="destructive" className="h-11" disabled={remove.isPending} onClick={() => void confirmDelete(period.id)}>
                        삭제 확인
                      </Button>
                    </div>
                  ) : (
                    <Button
                      variant="outline"
                      className="h-11 justify-self-start"
                      aria-label={`${formatDayTime(period.starts_at)} 시작 시험기간 삭제`}
                      onClick={() => setConfirmId(period.id)}
                    >
                      <Trash2 aria-hidden />삭제
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          )}
          <form className="grid gap-3 border-t pt-3" onSubmit={(event) => void submit(event)}>
            <div className="grid grid-cols-2 gap-3">
              <div className="grid gap-1.5">
                <Label htmlFor="exam-start">첫날</Label>
                <Input id="exam-start" type="date" required className="h-11" value={startDate} onChange={(event) => setStartDate(event.target.value)} />
              </div>
              <div className="grid gap-1.5">
                <Label htmlFor="exam-end">마지막 날</Label>
                <Input id="exam-end" type="date" required min={startDate} className="h-11" value={endDate} onChange={(event) => setEndDate(event.target.value)} />
              </div>
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="exam-note">메모(선택)</Label>
              <Input id="exam-note" maxLength={100} className="h-11" placeholder="기말고사" value={note} onChange={(event) => setNote(event.target.value)} />
            </div>
            <p className="text-xs text-muted-foreground">첫날 07:00부터 마지막 날 22:00까지 자정을 넘어 연속 개방합니다.</p>
            <Button type="submit" className="h-11" disabled={register.isPending}>
              {register.isPending ? '등록 중…' : '시험기간 등록'}
            </Button>
          </form>
        </>
      )}
      {message && <p role="status" className="rounded-lg bg-secondary p-3 text-sm">{message}</p>}
      {error && (
        <div role="alert" className="grid gap-2 rounded-lg bg-warning p-3 text-sm text-warning-foreground">
          <p>{errorMessage(error)}</p>
          {unauthorized && (
            <Button variant="outline" className="h-11 justify-self-start" onClick={onInvalidToken}>토큰 다시 입력</Button>
          )}
        </div>
      )}
    </section>
  )
}

function SeatStatusSection() {
  const seats = useSeats()
  const data = seats.data
  const zones = data ? [...new Set(data.seats.map((seat) => seat.zone))] : []

  return (
    <section className="grid gap-3 rounded-2xl border bg-card p-5" aria-labelledby="seat-status-title">
      <h2 id="seat-status-title" className="flex items-center gap-2 text-base font-semibold">
        <LayoutGrid className="size-4 text-primary" aria-hidden /> 좌석 현황
      </h2>
      {seats.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(seats.error)}</p>}
      {seats.isPending && <p role="status" className="text-sm text-muted-foreground">좌석 현황을 불러오는 중입니다.</p>}
      {data && (
        <>
          <p className="text-sm">
            빈자리 <strong className="text-lg text-primary">{data.summary.available}</strong> / {data.summary.total}석
            <span className="ml-2 text-xs text-muted-foreground">
              {data.status_updated_at ? `${formatDayTime(data.status_updated_at)} 갱신` : '갱신 기록 없음'}
            </span>
          </p>
          {data.stale && (
            <p className="rounded-lg bg-warning p-3 text-sm text-warning-foreground">
              좌석 현황이 60초 넘게 갱신되지 않았습니다. 학생 화면에도 오래됨 경고가 표시됩니다.
            </p>
          )}
          <table className="w-full text-sm">
            <caption className="sr-only">존별 빈자리</caption>
            <thead className="text-left text-xs text-muted-foreground">
              <tr><th scope="col" className="py-1 font-medium">존</th><th scope="col" className="font-medium">빈자리</th><th scope="col" className="font-medium">이용 중</th><th scope="col" className="font-medium">전체</th></tr>
            </thead>
            <tbody className="tabular-nums">
              {zones.map((zone) => {
                const zoneSeats = data.seats.filter((seat) => seat.zone === zone)
                const count = (status: string) => zoneSeats.filter((seat) => seat.status === status).length
                return (
                  <tr key={zone} className="border-t">
                    <th scope="row" className="py-2 text-left font-semibold">{zone}존</th>
                    <td>{count('available')}</td>
                    <td>{count('occupied')}</td>
                    <td>{zoneSeats.length}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          <Button asChild variant="outline" className="h-11 justify-self-start">
            <Link to="/map">배치도 보기</Link>
          </Button>
        </>
      )}
    </section>
  )
}
