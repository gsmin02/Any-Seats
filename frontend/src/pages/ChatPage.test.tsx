import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { renderApp, signIn, SERVER_NOW, stubApi } from '@/test/render'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('챗봇 화면', () => {
  it('대화 전에는 짧은 환영 안내와 추천 질문 4개를 보여 준다', () => {
    signIn()
    stubApi({})
    renderApp('/chat')
    expect(screen.getByText('빈자리·운영시간·이용 규정을 물어보세요.')).toBeInTheDocument()
    expect(screen.getByText('좌석 배정은 학교 앱에서 진행합니다.')).toBeInTheDocument()
    const chips = within(screen.getByRole('group', { name: '추천 질문' })).getAllByRole('button')
    expect(chips.map((chip) => chip.textContent)).toEqual([
      '창가·콘센트 빈자리와 연장 규정',
      '오늘 운영시간',
      '좌석 연장 방법',
      '내 이용 현황',
    ])
    expect(screen.queryByText(/근거 문서|로컬 모델/)).not.toBeInTheDocument()
  })

  it('답을 기다리는 동안 관례적인 로딩 문구를 보이고, 대화 뒤에는 입력창 위 칩 바로 옮긴다', async () => {
    signIn()
    let answer: (value: Response) => void = () => {}
    const fetchMock = stubApi({})
    const fallback = fetchMock.getMockImplementation()!
    fetchMock.mockImplementation((input, init) =>
      String(input) === '/api/chat'
        ? new Promise<Response>((resolve) => { answer = resolve })
        : fallback(input, init),
    )
    const user = userEvent.setup()
    renderApp('/chat')

    await user.click(screen.getByRole('button', { name: '오늘 운영시간' }))
    expect(await screen.findByRole('status')).toHaveTextContent('답변을 준비하고 있습니다…')
    expect(screen.queryByText(/20초|로컬 모델/)).not.toBeInTheDocument()

    answer(new Response(JSON.stringify({
      server_now: SERVER_NOW,
      answer: '지금 열려 있습니다. 폐관은 12월 02일 22:00입니다.',
      fallback: null,
      citations: [],
      card: null,
    })))
    expect(await screen.findByText(/폐관은 12월 02일 22:00입니다/)).toBeInTheDocument()
    expect(screen.queryByText('빈자리·운영시간·이용 규정을 물어보세요.')).not.toBeInTheDocument()

    const composer = screen.getByRole('textbox', { name: '질문' }).closest('[data-chat-composer]')
    expect(composer).not.toBeNull()
    expect(within(composer as HTMLElement).getByRole('group', { name: '추천 질문' })).toBeInTheDocument()
  })
})
