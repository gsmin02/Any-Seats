import { UserRound } from 'lucide-react'
import { type FormEvent, useState } from 'react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { saveStudent, useStudent, validateStudent } from '@/lib/student'

interface StudentFieldsProps {
  studentNo: string
  name: string
  onStudentNoChange: (value: string) => void
  onNameChange: (value: string) => void
}

/** 학번·이름 입력칸. 시연에서는 가상 학번만 쓴다(ADR 0020). */
export function StudentFields({
  studentNo,
  name,
  onStudentNoChange,
  onNameChange,
}: StudentFieldsProps) {
  return (
    <div className="grid grid-cols-[3fr_2fr] gap-3">
      <div className="grid gap-1.5">
        <Label htmlFor="student-no">학번</Label>
        <Input
          id="student-no"
          inputMode="numeric"
          autoComplete="off"
          maxLength={10}
          placeholder="2026000001"
          className="h-11"
          value={studentNo}
          onChange={(event) => onStudentNoChange(event.target.value.replace(/\D/g, ''))}
        />
      </div>
      <div className="grid gap-1.5">
        <Label htmlFor="student-name">이름</Label>
        <Input
          id="student-name"
          autoComplete="off"
          maxLength={30}
          placeholder="김자리"
          className="h-11"
          value={name}
          onChange={(event) => onNameChange(event.target.value)}
        />
      </div>
    </div>
  )
}

function StudentForm({ onDone }: { onDone: () => void }) {
  const student = useStudent()
  const [studentNo, setStudentNo] = useState(student?.studentNo ?? '')
  const [name, setName] = useState(student?.name ?? '')
  const [error, setError] = useState<string | null>(null)

  function submit(event: FormEvent) {
    event.preventDefault()
    const problem = validateStudent(studentNo, name)
    setError(problem)
    if (problem) return
    saveStudent({ studentNo, name })
    toast.success('학번과 이름을 저장했습니다.')
    onDone()
  }

  return (
    <form onSubmit={submit} className="grid gap-4 px-4 pb-6">
      <StudentFields
        studentNo={studentNo}
        name={name}
        onStudentNoChange={setStudentNo}
        onNameChange={setName}
      />
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <Button type="submit" className="h-12 text-base">
        저장
      </Button>
    </form>
  )
}

export function StudentSheet({
  open,
  onOpenChange,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="bottom" className="mx-auto max-w-[430px] rounded-t-2xl">
        <SheetHeader>
          <SheetTitle>학번과 이름</SheetTitle>
          <SheetDescription>
            내 이용과 알림을 찾는 데만 씁니다. 시연에서는 가상 학번(예: 2026000001)을 입력해
            주세요.
          </SheetDescription>
        </SheetHeader>
        <StudentForm onDone={() => onOpenChange(false)} />
      </SheetContent>
    </Sheet>
  )
}

/** 상단의 학번·이름 버튼. 입력 전이면 입력을 권한다. */
export function StudentButton() {
  const student = useStudent()
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button
        variant="ghost"
        className="h-11 gap-1.5 px-2.5 text-sm"
        onClick={() => setOpen(true)}
        aria-label={student ? `${student.name} 학번·이름 바꾸기` : '학번·이름 입력'}
      >
        <UserRound className="size-4.5" aria-hidden />
        <span className="max-w-20 truncate">{student ? student.name : '학번 입력'}</span>
      </Button>
      <StudentSheet open={open} onOpenChange={setOpen} />
    </>
  )
}
