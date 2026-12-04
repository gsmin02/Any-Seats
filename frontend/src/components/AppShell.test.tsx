import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { renderApp, stubApi } from '@/test/render'

beforeEach(() => {
  stubApi({})
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('AppShell', () => {
  it('하단 4탭과 학생 프로젝트 표기를 보여 준다', () => {
    renderApp()
    const nav = screen.getByRole('navigation', { name: '주 메뉴' })
    const labels = Array.from(nav.querySelectorAll('a')).map((link) => link.textContent)
    expect(labels).toEqual(['홈', '배치도', '챗봇', '내 이용'])
    expect(screen.getByText('학생 프로젝트')).toBeInTheDocument()
  })

  it('지금 화면의 탭을 표시한다', () => {
    renderApp('/chat')
    expect(screen.getByRole('link', { name: '챗봇' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('heading', { name: '챗봇은 준비 중입니다' })).toBeInTheDocument()
  })

  it('학번·이름을 검사해 이 기기에 저장한다', async () => {
    const user = userEvent.setup()
    renderApp()

    await user.click(screen.getByRole('button', { name: '학번·이름 입력' }))
    await user.type(screen.getByLabelText('학번'), '20260001')
    await user.type(screen.getByLabelText('이름'), '김자리')
    await user.click(screen.getByRole('button', { name: '저장' }))
    expect(screen.getByRole('alert')).toHaveTextContent('학번은 숫자 10자리로 입력해 주세요.')

    await user.type(screen.getByLabelText('학번'), '01')
    await user.click(screen.getByRole('button', { name: '저장' }))

    expect(JSON.parse(localStorage.getItem('anyseats.student') ?? 'null')).toEqual({
      studentNo: '2026000101',
      name: '김자리',
    })
    expect(await screen.findByRole('button', { name: '김자리 학번·이름 바꾸기' })).toBeVisible()
  })
})
