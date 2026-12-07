import { Armchair, Clock3, House, LayoutGrid, MessageCircle } from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router'

import { DemoModeBar } from '@/components/DemoTools'
import { NotificationBell } from '@/components/NotificationBell'
import { StudentButton } from '@/components/StudentSheet'

const TABS = [
  { to: '/', label: '홈', icon: House, end: true },
  { to: '/map', label: '배치도', icon: LayoutGrid, end: false },
  { to: '/chat', label: '챗봇', icon: MessageCircle, end: false },
  { to: '/me', label: '내 이용', icon: Clock3, end: false },
]

/** 모바일 단일 뷰(최대 너비 430px): 상단 알림 벨, 하단 4탭(ADR 0013). */
export function AppShell() {
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[430px] flex-col bg-background">
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b bg-card/95 px-4 backdrop-blur">
        <Link to="/" className="flex min-h-11 items-center gap-2" aria-label="자리있니 홈">
          <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <Armchair className="size-4.5" aria-hidden />
          </span>
          <span className="grid leading-none">
            <span className="text-[17px] font-bold tracking-tight text-brand-deep">자리있니</span>
            <span className="mt-1 text-[11px] font-medium text-muted-foreground">학생 프로젝트</span>
          </span>
        </Link>
        <div className="flex items-center">
          <StudentButton />
          <NotificationBell />
        </div>
      </header>
      <DemoModeBar />

      <main className="flex-1 px-4 pt-4 pb-28">
        <Outlet />
      </main>

      <nav
        aria-label="주 메뉴"
        className="fixed bottom-0 left-1/2 z-30 grid w-full max-w-[430px] -translate-x-1/2 grid-cols-4 border-t bg-card pb-[env(safe-area-inset-bottom)]"
      >
        {TABS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `flex min-h-14 flex-col items-center justify-center gap-0.5 text-xs font-medium transition-colors ${
                isActive ? 'text-primary' : 'text-muted-foreground hover:text-foreground'
              }`
            }
          >
            <Icon className="size-5" aria-hidden />
            {label}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
