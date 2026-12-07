import { Armchair, LayoutGrid, Loader2, MessageCircle, Send } from 'lucide-react'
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

// 추천 질문은 서버의 질문 분류(backend/app/chat/intent.py)와 3분 데모 흐름에 맞춘다.
const QUESTIONS = [
  '창가·콘센트 빈자리, 연장 규정',
  '오늘 운영시간',
  '좌석 연장 방법',
  '내 이용 현황',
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
        <div className="grid justify-items-center gap-3 rounded-2xl border bg-card px-4 py-8 text-center">
          <p className="text-sm text-muted-foreground">학번을 입력하면 챗봇을 이용할 수 있습니다.</p>
          <Button className="h-11 px-6" onClick={() => setIdentityOpen(true)}>학번 입력</Button>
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
  const started = turns.length > 0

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
        answer: `${UNKNOWN}. 잠시 후 다시 묻거나 배치도에서 확인해 주세요.`,
        fallback: 'tool_error',
        citations: [],
        card: null,
      }
    }
    setTurns((previous) => [...previous.slice(0, -1), { question, reply }])
  }

  const chips = (
    <div
      className={started ? '-mx-4 flex gap-2 overflow-x-auto px-4 pb-2 [scrollbar-width:none]' : 'flex flex-wrap justify-center gap-2'}
      role="group"
      aria-label="추천 질문"
    >
      {QUESTIONS.map((question) => (
        <Button
          key={question}
          variant="outline"
          className={`h-11 shrink-0 rounded-full bg-card ${started ? 'px-3.5 text-[13px]' : ''}`}
          disabled={pending}
          onClick={() => void ask(question)}
        >
          {question}
        </Button>
      ))}
    </div>
  )

  return (
    <>
      {!started && (
        <section className="grid justify-items-center gap-4 px-2 pt-6 text-center" aria-label="시작 안내">
          <span className="flex size-12 items-center justify-center rounded-full bg-secondary text-primary">
            <MessageCircle className="size-6" aria-hidden />
          </span>
          <div className="grid gap-1">
            <p className="font-semibold">빈자리·운영시간·이용 규정을 물어보세요.</p>
            <p className="text-sm text-muted-foreground">좌석 배정은 학교 앱에서 진행합니다.</p>
          </div>
          {chips}
        </section>
      )}
      <ol className="grid gap-4" aria-label="대화" aria-live="polite">
        {turns.map(({ question, reply }, index) => (
          <li key={index} className="grid gap-2">
            <p className="max-w-[85%] justify-self-end rounded-2xl rounded-br-sm bg-primary px-4 py-2.5 text-sm text-primary-foreground">{question}</p>
            {reply ? (
              <div className="grid max-w-[92%] gap-3 justify-self-start rounded-2xl rounded-tl-sm border bg-card p-4">
                <p className="text-sm leading-relaxed whitespace-pre-wrap">{reply.answer}</p>
                {reply.answer.includes(UNKNOWN) && (
                  <Button asChild variant="outline" className="h-11 justify-self-start">
                    <Link to="/map"><LayoutGrid aria-hidden />배치도 바로가기</Link>
                  </Button>
                )}
                {reply.card && (
                  <ul className="grid gap-2" aria-label="추천 좌석">
                    {reply.card.seats.map((seat) => (
                      <li key={seat.seat_no} className="flex items-center justify-between gap-2 rounded-xl bg-secondary p-2.5">
                        <div>
                          <p className="flex items-center gap-1.5 text-sm font-semibold"><Armchair className="size-4" aria-hidden />{seat.seat_no}석</p>
                          <p className="mt-1 text-xs text-muted-foreground">{SEAT_ATTRIBUTES.filter(({ key }) => seat[key]).map(({ label }) => label).join(' · ')}</p>
                        </div>
                        <Button variant="outline" className="h-11 bg-card" aria-label={`${seat.seat_no}석 배정 완료 안내`} onClick={() => setSelected(seat)}>배정 완료</Button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ) : (
              <p role="status" className="flex items-center gap-2 justify-self-start rounded-2xl rounded-tl-sm border bg-card px-4 py-3 text-sm text-muted-foreground">
                <Loader2 className="size-4 animate-spin" aria-hidden />답변을 준비하고 있습니다…
              </p>
            )}
          </li>
        ))}
      </ol>
      {/* 하단 고정 입력창 높이만큼 비워 마지막 메시지가 가려지지 않게 한다. */}
      <div ref={end} aria-hidden className={started ? 'h-24' : 'h-4'} />
      <div
        data-chat-composer
        data-with-chips={started ? '' : undefined}
        className="fixed bottom-[calc(3.5rem+1px+env(safe-area-inset-bottom))] left-1/2 z-20 w-full max-w-[430px] -translate-x-1/2 border-t bg-card/95 px-4 pt-2 pb-2 backdrop-blur"
      >
        {started && chips}
        <form className="flex gap-2" onSubmit={(event) => { event.preventDefault(); void ask(message.trim()) }}>
          <Input className="h-11 rounded-full bg-background px-4" value={message} onChange={(event) => setMessage(event.target.value)} aria-label="질문" maxLength={500} placeholder="궁금한 점을 입력하세요" />
          <Button type="submit" size="icon" className="size-11 shrink-0 rounded-full" disabled={!message.trim() || pending} aria-label="보내기">
            <Send aria-hidden />
          </Button>
        </form>
      </div>
      {selected && <AssignmentSheet seat={selected} onClose={() => setSelected(null)} />}
    </>
  )
}
