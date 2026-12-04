// 학번·이름 간이 식별(ADR 0014). 시연 전용이며 이 기기의 localStorage에만 둔다.

import { useSyncExternalStore } from 'react'

export interface Student {
  studentNo: string
  name: string
}

export const STUDENT_NO_PATTERN = /^[0-9]{10}$/

const KEY = 'anyseats.student'
const listeners = new Set<() => void>()

// localStorage를 쓸 수 없는 환경(일부 사생활 보호 모드)에서는 이번 화면 동안만 기억한다.
let fallback: string | null = null

function readRaw(): string | null {
  try {
    return localStorage.getItem(KEY)
  } catch {
    return fallback
  }
}

function parse(raw: string | null): Student | null {
  try {
    const value = JSON.parse(raw ?? 'null') as Partial<Student> | null
    if (typeof value?.studentNo === 'string' && typeof value.name === 'string') {
      return { studentNo: value.studentNo, name: value.name }
    }
  } catch {
    // 값이 깨졌으면 입력하지 않은 것으로 본다.
  }
  return null
}

// 같은 값이면 같은 객체를 돌려줘야 useSyncExternalStore가 다시 그리지 않는다.
let cachedRaw: string | null | undefined
let cached: Student | null = null

function snapshot(): Student | null {
  const raw = readRaw()
  if (raw !== cachedRaw) {
    cachedRaw = raw
    cached = parse(raw)
  }
  return cached
}

export function saveStudent(student: Student) {
  const raw = JSON.stringify({ studentNo: student.studentNo, name: student.name.trim() })
  fallback = raw
  try {
    localStorage.setItem(KEY, raw)
  } catch {
    // 저장하지 못해도 이번 화면에서는 fallback으로 쓴다.
  }
  listeners.forEach((listener) => listener())
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

/** 입력한 학번·이름. 입력 전이면 null. */
export function useStudent(): Student | null {
  return useSyncExternalStore(subscribe, snapshot)
}

/** 입력값 검사. 문제가 없으면 null. */
export function validateStudent(studentNo: string, name: string): string | null {
  if (!STUDENT_NO_PATTERN.test(studentNo)) return '학번은 숫자 10자리로 입력해 주세요.'
  const trimmed = name.trim()
  if (trimmed.length < 1 || trimmed.length > 30) return '이름은 1~30자로 입력해 주세요.'
  return null
}
