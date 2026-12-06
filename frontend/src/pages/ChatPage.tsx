import { Armchair, LayoutGrid, Send } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'

import { AssignmentSheet } from '@/components/AssignmentSheet'
import { StudentSheet } from '@/components/StudentSheet'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api } from '@/lib/api'
import { useStudent } from '@/lib/student'
import { SEAT_ATTRIBUTES } from '@/lib/seat-attributes'
import type { ChatReply, Seat } from '@/lib/types'

const QUESTIONS = [
  '창가에 콘센트 있는 자리 찾아줘, 연장 규정도',
  '오늘 몇 시까지 해?',
  '좌석은 어떻게 연장해?',
  '내 좌석 이용 상태 알려줘',
]
const UNKNOWN = '확인되지 않습니다'

type Turn = { question: string; reply?: ChatReply }

export function ChatPage() {
  const student = useStudent()
  const [identityOpen, setIdentityOpen] = useState(false)

  return (
    <div className="grid gap-4">
      <h1 className="text-2xl font-bold tracking-tight">챗봇</h1>
      {student ? (
        <Conversation key={student.studentNo} studentNo={student.studentNo} />
      ) : (
        <div className="grid justify-items-start gap-3 rounded-2xl border bg-card p-4">
          <p className="text-sm text-muted-foreground">학번과 이름을 입력하면 챗봇을 이용할 수 있습니다.</p>
          <Button className="h-11" onClick={() => setIdentityOpen(true)}>학번·이름 입력</Button>
        </div>
      )}
      <StudentSheet open={identityOpen} onOpenChange={setIdentityOpen} />
    </div>
  )
}

function Conversation({ studentNo }: { studentNo: string }) {
  const [message, setMessage] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const [selected, setSelected] = useState<Seat | null>(null)
  const end = useRef<HTMLDivElement>(null)
  const pending = turns.length > 0 && !turns.at(-1)?.reply

  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView?.({ block: 'nearest' })
  }, [turns])

  async function ask(question: string) {
    if (!question.trim() || pending) return
    setMessage('')
    setTurns((previous) => [...previous, { question }])
    let reply: ChatReply
    try {
      reply = await api<ChatReply>('/chat', {
        method: 'POST',
        studentNo,
        body: { message: question },
        signal: AbortSignal.timeout(22_000),
      })
    } catch {
      reply = {
        answer: `${UNKNOWN}. 서버에서 답을 받지 못했습니다. 배치도에서 직접 확인해 주세요.`,
        fallback: 'tool_error',
        citations: [],
        card: null,
      }
    }
    setTurns((previous) => [...previous.slice(0, -1), { question, reply }])
  }

  return (
    <>
      <div className="flex flex-wrap gap-2" role="group" aria-label="추천 질문">
        {QUESTIONS.map((question) => (
          <Button key={question} variant="outline" className="h-11 rounded-full" disabled={pending} onClick={() => void ask(question)}>
            {question}
          </Button>
        ))}
      </div>
      {turns.length === 0 && (
        <p className="rounded-2xl border border-dashed bg-card p-4 text-sm leading-relaxed text-muted-foreground">
          빈자리 조건, 운영 시간, 좌석 규정, 내 이용을 물어보세요. 규정 답변에는 근거 문서 절을 붙이고,
          근거가 없으면 확인되지 않는다고 답합니다. 좌석 배정은 학교 좌석 앱에서 직접 해 주세요.
        </p>
      )}
      <ol className="grid gap-4" aria-label="대화" aria-live="polite">
        {turns.map(({ question, reply }, index) => (
          <li key={index} className="grid gap-2">
            <p className="max-w-[90%] justify-self-end rounded-2xl rounded-br-sm bg-primary px-4 py-3 text-sm text-primary-foreground">{question}</p>
            <div className="grid gap-3 rounded-2xl rounded-tl-sm border bg-card p-4">
              <p className="text-sm leading-relaxed whitespace-pre-wrap">{reply?.answer ?? '확인 중입니다… 로컬 모델이 답을 만들면 20초까지 걸릴 수 있습니다.'}</p>
              {reply?.answer.includes(UNKNOWN) && (
                <Button asChild variant="outline" className="h-11 justify-self-start">
                  <Link to="/map"><LayoutGrid aria-hidden />배치도 바로가기</Link>
                </Button>
              )}
              {reply?.card && (
                <ul className="grid gap-2" aria-label="추천 좌석">
                  {reply.card.seats.map((seat) => (
                    <li key={seat.seat_no} className="flex items-center justify-between gap-2 rounded-xl bg-secondary p-2.5">
                      <div>
                        <p className="flex items-center gap-1.5 text-sm font-semibold"><Armchair className="size-4" aria-hidden />{seat.seat_no}석</p>
                        <p className="mt-1 text-xs text-muted-foreground">{SEAT_ATTRIBUTES.filter(({ key }) => seat[key]).map(({ label }) => label).join(' · ')}</p>
                      </div>
                      <Button variant="outline" className="h-11" aria-label={`${seat.seat_no}석 배정 완료 안내`} onClick={() => setSelected(seat)}>배정 완료</Button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </li>
        ))}
      </ol>
      <form className="flex gap-2" onSubmit={(event) => { event.preventDefault(); void ask(message.trim()) }}>
        <Input className="h-11 bg-card" value={message} onChange={(event) => setMessage(event.target.value)} aria-label="질문" maxLength={500} placeholder="열람실에 대해 물어보세요" />
        <Button type="submit" size="icon" className="size-11 shrink-0" disabled={!message.trim() || pending} aria-label="보내기">
          <Send aria-hidden />
        </Button>
      </form>
      <div ref={end} />
      {selected && <AssignmentSheet seat={selected} onClose={() => setSelected(null)} />}
    </>
  )
}
