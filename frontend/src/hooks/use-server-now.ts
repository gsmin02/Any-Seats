import { useEffect, useState } from 'react'

import { serverNow } from '@/lib/api'

/** 1초마다 바뀌는 서버 시각(ms). 남은 시간 타이머와 상대 시각에 쓴다. */
export function useServerNow(intervalMs = 1000): number {
  const [now, setNow] = useState(serverNow)
  useEffect(() => {
    const timer = setInterval(() => setNow(serverNow()), intervalMs)
    return () => clearInterval(timer)
  }, [intervalMs])
  return now
}
