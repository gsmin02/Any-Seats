import { PanelsTopLeft, Plug, Sun } from 'lucide-react'

export const SEAT_ATTRIBUTES = [
  { key: 'window', label: '창가', icon: Sun },
  { key: 'outlet', label: '콘센트', icon: Plug },
  { key: 'partition', label: '칸막이', icon: PanelsTopLeft },
] as const
