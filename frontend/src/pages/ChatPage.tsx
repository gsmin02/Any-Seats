import { LayoutGrid, MessageCircle } from 'lucide-react'
import { Link } from 'react-router'

import { Button } from '@/components/ui/button'

/** 챗봇(STEP 2에서 연결). 지금은 배치도의 조건 검색으로 안내한다. */
export function ChatPage() {
  return (
    <section className="flex flex-col items-center gap-4 rounded-2xl bg-card px-6 py-12 text-center ring-1 ring-foreground/10">
      <span className="flex size-12 items-center justify-center rounded-full bg-secondary text-primary">
        <MessageCircle className="size-6" aria-hidden />
      </span>
      <div className="grid gap-1.5">
        <h1 className="text-lg font-semibold">챗봇은 준비 중입니다</h1>
        <p className="text-sm text-muted-foreground">
          지금은 배치도에서 창가·콘센트·칸막이 조건으로 빈자리를 찾을 수 있습니다.
        </p>
      </div>
      <Button asChild className="h-11 px-4">
        <Link to="/map">
          <LayoutGrid aria-hidden />
          배치도에서 찾기
        </Link>
      </Button>
    </section>
  )
}
