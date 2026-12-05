import { type FormEvent, useState } from 'react'
import { toast } from 'sonner'

import { StudentFields } from '@/components/StudentSheet'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { useRegisterUsage } from '@/hooks/queries'
import { errorMessage } from '@/lib/api'
import { SEAT_ATTRIBUTES } from '@/lib/seat-attributes'
import { saveStudent, useStudent, validateStudent } from '@/lib/student'
import { formatDayTime } from '@/lib/time'
import type { Seat } from '@/lib/types'

export function AssignmentSheet({ seat, onClose }: { seat: Seat; onClose: () => void }) {
  const student = useStudent()
  const register = useRegisterUsage()
  const [studentNo, setStudentNo] = useState(student?.studentNo ?? '')
  const [name, setName] = useState(student?.name ?? '')
  const [error, setError] = useState<string | null>(null)
  const [showSchoolApp, setShowSchoolApp] = useState(false)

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
        toast.success(`${seat.seat_no}석 이용을 기록했습니다. 종료 예정 ${formatDayTime(result.usage.ends_at)}`)
      }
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
            {SEAT_ATTRIBUTES.filter(({ key }) => seat[key]).map(({ key, label, icon: Icon }) => (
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
          <Button
            type="button"
            variant="outline"
            className="h-11"
            aria-expanded={showSchoolApp}
            aria-controls="school-app-guidance"
            onClick={() => setShowSchoolApp((visible) => !visible)}
          >
            학교 앱 열기
          </Button>
          <p id="school-app-guidance" hidden={!showSchoolApp} className="text-sm text-muted-foreground">
            기기에서 학교 좌석 앱을 열어 {seat.seat_no}석을 배정해 주세요.
            이 화면으로 돌아와 ‘배정 완료’를 누르면 이용을 기록합니다.
          </p>
          <Button type="submit" className="h-12" disabled={register.isPending}>
            {register.isPending ? '기록 중…' : '배정 완료'}
          </Button>
        </form>
      </SheetContent>
    </Sheet>
  )
}

