import { Bell } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { NOTIFICATION_POLL_MS, useMarkAllRead, useMarkRead, useNotifications } from '@/hooks/queries'
import { useServerNow } from '@/hooks/use-server-now'
import { errorMessage } from '@/lib/api'
import { useStudent } from '@/lib/student'
import { formatRelative } from '@/lib/time'

export function NotificationBell() {
  const student = useStudent()
  return <NotificationInbox key={student?.studentNo} studentNo={student?.studentNo} />
}

function NotificationInbox({ studentNo }: { studentNo?: string }) {
  const query = useNotifications(studentNo)
  const markRead = useMarkRead(studentNo)
  const markAllRead = useMarkAllRead(studentNo)
  const now = useServerNow(NOTIFICATION_POLL_MS)
  const [open, setOpen] = useState(false)
  const unread = query.data?.unread_count ?? 0
  const notifications = query.data?.notifications
  const previousIds = useRef<Set<number> | null>(null)

  useEffect(() => {
    if (!notifications) return
    const seen = previousIds.current
    previousIds.current = new Set(notifications.map(({ id }) => id))
    if (!seen) return
    for (const notification of notifications.toReversed()) {
      if (!seen.has(notification.id) && notification.valid && !notification.read_at) {
        toast(notification.title, { description: notification.body })
      }
    }
  }, [notifications])

  return (
    <Sheet open={open} onOpenChange={(nextOpen) => {
      setOpen(nextOpen)
      markRead.reset()
      markAllRead.reset()
      if (nextOpen && studentNo) void query.refetch()
    }}>
      <SheetTrigger asChild>
        <Button variant="ghost" size="icon" className="relative size-11" aria-label={unread ? `알림, 읽지 않음 ${unread}건` : '알림'}>
          <Bell aria-hidden />
          {unread > 0 && (
            <span aria-hidden className="absolute top-1 right-1 min-w-4 rounded-full bg-primary px-1 text-[10px] font-semibold text-primary-foreground">
              {unread}
            </span>
          )}
        </Button>
      </SheetTrigger>
      <SheetContent side="bottom" className="mx-auto max-h-[80dvh] max-w-[430px] overflow-y-auto rounded-t-2xl">
        <SheetHeader>
          <SheetTitle>알림함</SheetTitle>
          <SheetDescription>{studentNo ? '입실 확인 안내와 이용 기록을 확인합니다.' : '상단에서 학번과 이름을 입력하면 알림을 볼 수 있습니다.'}</SheetDescription>
        </SheetHeader>
        {studentNo && (
          <div className="grid gap-3 px-4 pb-6">
            {query.isPending && <p role="status" className="text-sm text-muted-foreground">알림을 불러오는 중입니다.</p>}
            {query.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(query.error)}</p>}
            {markRead.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(markRead.error)}</p>}
            {markAllRead.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(markAllRead.error)}</p>}
            {query.data?.notifications.length === 0 && <p className="text-sm text-muted-foreground">받은 알림이 없습니다.</p>}
            {notifications?.some(({ read_at }) => !read_at) && (
              <Button
                className="h-11 justify-self-end"
                variant="outline"
                disabled={markAllRead.isPending || markRead.isPending}
                onClick={() => markAllRead.mutate()}
              >
                모두 읽음
              </Button>
            )}
            <ul className="grid gap-2">
              {query.data?.notifications.map((notification) => (
                <li key={notification.id} className={`grid gap-1.5 rounded-xl border p-3 ${!notification.read_at && notification.valid ? 'bg-secondary' : 'bg-card'}`}>
                  <div className="flex flex-wrap items-baseline justify-between gap-x-2">
                    <h3 className="text-sm font-semibold">{notification.title}</h3>
                    <time className="text-xs text-muted-foreground" dateTime={notification.created_at}>
                      {formatRelative(notification.created_at, now)}
                    </time>
                  </div>
                  <p className="text-sm text-muted-foreground">{notification.body}</p>
                  {!notification.valid && <p className="text-xs text-muted-foreground">효력이 끝난 알림</p>}
                  {!notification.read_at && (
                    <Button
                      className="h-11 justify-self-start"
                      variant="outline"
                      disabled={markRead.isPending || markAllRead.isPending}
                      onClick={() => markRead.mutate(notification.id)}
                      aria-label={`${notification.title} 읽음 처리`}
                    >
                      읽음 처리
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </SheetContent>
    </Sheet>
  )
}
