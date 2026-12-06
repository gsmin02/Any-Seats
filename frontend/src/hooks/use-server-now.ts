import { useEffect, useState } from 'react'

import { onServerClockChange, serverNow } from '@/lib/api'

/** 1초마다, 그리고 서버 시계 차이가 바뀌면 곧바로 갱신되는 서버 시각(ms). 남은 시간 타이머와 상대 시각에 쓴다. */
export function useServerNow(intervalMs = 1000): number {
  const [now, setNow] = useState(serverNow)
  useEffect(() => {
    const update = () => setNow(serverNow())
    const timer = setInterval(update, intervalMs)
    // 새로고침 직후나 시연 시계를 옮긴 직후에는 다음 틱을 기다리지 않고 서버 시각으로 맞춘다.
    const unsubscribe = onServerClockChange(update)
    return () => {
      clearInterval(timer)
      unsubscribe()
    }
  }, [intervalMs])
  return now
}
