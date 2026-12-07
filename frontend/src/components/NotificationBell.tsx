import { Bell } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'

import { StudentSheet } from '@/components/StudentSheet'
import { Badge } from '@/components/ui/badge'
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
  const [studentOpen, setStudentOpen] = useState(false)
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
    <>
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
          <SheetHeader className="flex-row items-center justify-between gap-2 pr-14">
            <SheetTitle className="text-lg font-semibold">알림함</SheetTitle>
            <SheetDescription className="sr-only">입실 확인과 종료 예고 알림</SheetDescription>
            {notifications?.some(({ read_at }) => !read_at) && (
              <Button
                variant="ghost"
                className="h-11 px-2 text-sm text-primary"
                disabled={markAllRead.isPending || markRead.isPending}
                onClick={() => markAllRead.mutate()}
              >
                모두 읽음
              </Button>
            )}
          </SheetHeader>
          {!studentNo ? (
            <div className="grid justify-items-center gap-3 px-4 pt-2 pb-8 text-center">
              <p className="text-sm text-muted-foreground">학번을 입력하면 알림을 볼 수 있습니다.</p>
              <Button className="h-11 px-6" onClick={() => { setOpen(false); setStudentOpen(true) }}>
                학번 입력
              </Button>
            </div>
          ) : (
            <div className="grid gap-2 px-4 pb-6">
              {query.isPending && <p role="status" className="text-sm text-muted-foreground">불러오는 중…</p>}
              {query.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(query.error)}</p>}
              {markRead.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(markRead.error)}</p>}
              {markAllRead.isError && <p role="alert" className="text-sm text-destructive">{errorMessage(markAllRead.error)}</p>}
              {notifications?.length === 0 && (
                <p className="py-8 text-center text-sm text-muted-foreground">받은 알림이 없습니다.</p>
              )}
              <ul className="grid gap-2">
                {notifications?.map((notification) => {
                  const fresh = !notification.read_at && notification.valid
                  return (
                    <li
                      key={notification.id}
                      className={`flex items-start gap-2.5 rounded-xl border p-3 ${fresh ? 'border-primary/30 bg-secondary' : 'bg-card'}`}
                    >
                      <span
                        aria-hidden
                        className={`mt-1.5 size-2 shrink-0 rounded-full ${fresh ? 'bg-primary' : 'bg-transparent'}`}
                      />
                      <div className="grid min-w-0 flex-1 gap-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <h3 className={`text-sm ${fresh ? 'font-semibold' : 'font-medium text-muted-foreground'}`}>
                            {fresh && <span className="sr-only">읽지 않음, </span>}
                            {notification.title}
                          </h3>
                          {!notification.valid && <Badge variant="outline" className="text-muted-foreground">지난 알림</Badge>}
                        </div>
                        <p className="text-sm text-muted-foreground">{notification.body}</p>
                        <time className="text-xs text-muted-foreground" dateTime={notification.created_at}>
                          {formatRelative(notification.created_at, now)}
                        </time>
                      </div>
                      {!notification.read_at && (
                        <Button
                          variant="ghost"
                          className="-my-1 -mr-1 h-11 shrink-0 px-2.5 text-xs text-primary"
                          disabled={markRead.isPending || markAllRead.isPending}
                          onClick={() => markRead.mutate(notification.id)}
                          aria-label={`${notification.title} 읽음 처리`}
                        >
                          읽음
                        </Button>
                      )}
                    </li>
                  )
                })}
              </ul>
            </div>
          )}
        </SheetContent>
      </Sheet>
      <StudentSheet open={studentOpen} onOpenChange={setStudentOpen} />
    </>
  )
}
