import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { renderApp, SERVER_NOW, stubApi } from '@/test/render'

const PERIOD = {
  id: 1,
  starts_at: '2026-12-02T07:00:00+09:00',
  ends_at: '2026-12-06T22:00:00+09:00',
  note: '기말고사',
  created_at: SERVER_NOW,
}

afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

function examSection() {
  return screen.getByRole('region', { name: '시험기간' })
}

async function saveToken(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText('ADMIN_TOKEN'), 'secret')
  await user.click(screen.getByRole('button', { name: '저장' }))
}

describe('관리자 화면', () => {
  it('토큰을 헤더에 담아 날짜만으로 시험기간을 등록한다', async () => {
    let periods: unknown[] = []
    const fetchMock = stubApi({
      'GET /admin/exam-periods': () => ({ body: { server_now: SERVER_NOW, exam_periods: periods } }),
      'POST /admin/exam-periods': () => {
        periods = [PERIOD]
        return { status: 201, body: { server_now: SERVER_NOW, exam_period: PERIOD } }
      },
    })
    const user = userEvent.setup()
    renderApp('/admin')

    expect(screen.getByRole('heading', { name: '관리자' })).toBeInTheDocument()
    await saveToken(user)
    expect(await screen.findByText(/등록된 시험기간이 없습니다/)).toBeInTheDocument()

    await user.clear(screen.getByLabelText('첫날'))
    await user.type(screen.getByLabelText('첫날'), '2026-12-02')
    await user.clear(screen.getByLabelText('마지막 날'))
    await user.type(screen.getByLabelText('마지막 날'), '2026-12-06')
    await user.type(screen.getByLabelText('메모(선택)'), '기말고사')
    await user.click(screen.getByRole('button', { name: '시험기간 등록' }))

    expect(await screen.findByRole('status')).toHaveTextContent(
      '12월 2일 07:00~12월 6일 22:00을 시험기간으로 등록했습니다.',
    )
    const list = await screen.findByRole('list', { name: '등록된 시험기간' })
    expect(within(list).getByText('기말고사')).toBeInTheDocument()

    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')
    expect(post?.[1]?.headers).toMatchObject({ 'X-Admin-Token': 'secret' })
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      start_date: '2026-12-02',
      end_date: '2026-12-06',
      note: '기말고사',
    })
  })

  it('겹치는 기간은 서버 사유를 보여 준다', async () => {
    stubApi({
      'GET /admin/exam-periods': { body: { server_now: SERVER_NOW, exam_periods: [PERIOD] } },
      'POST /admin/exam-periods': {
        status: 409,
        body: { code: 'EXAM_PERIOD_OVERLAP', message: '이미 등록된 시험기간과 겹칩니다.', server_now: SERVER_NOW },
      },
    })
    const user = userEvent.setup()
    renderApp('/admin')
    await saveToken(user)
    await user.click(await screen.findByRole('button', { name: '시험기간 등록' }))
    expect(await within(examSection()).findByRole('alert')).toHaveTextContent('이미 등록된 시험기간과 겹칩니다.')
  })

  it('이용 중인 기록과 충돌하는 삭제는 확인 뒤 거절 사유를 보여 준다', async () => {
    stubApi({
      'GET /admin/exam-periods': { body: { server_now: SERVER_NOW, exam_periods: [PERIOD] } },
      'DELETE /admin/exam-periods/1': {
        status: 409,
        body: {
          code: 'EXAM_PERIOD_IN_USE',
          message: '이용 중인 기록 1건의 종료 시각이 늦어 바꿀 수 없습니다.',
          server_now: SERVER_NOW,
        },
      },
    })
    const user = userEvent.setup()
    renderApp('/admin')
    await saveToken(user)
    await user.click(await screen.findByRole('button', { name: '12월 2일 07:00 시작 시험기간 삭제' }))
    await user.click(screen.getByRole('button', { name: '삭제 확인' }))
    expect(await within(examSection()).findByRole('alert')).toHaveTextContent('이용 중인 기록 1건')
  })

  it('토큰이 틀리면 다시 입력하게 한다', async () => {
    stubApi({
      'GET /admin/exam-periods': {
        status: 401,
        body: { code: 'ADMIN_TOKEN_INVALID', message: '관리자 토큰이 올바르지 않습니다.', server_now: SERVER_NOW },
      },
    })
    const user = userEvent.setup()
    renderApp('/admin')
    await saveToken(user)
    expect(await within(examSection()).findByRole('alert')).toHaveTextContent('관리자 토큰이 올바르지 않습니다.')
    await user.click(screen.getByRole('button', { name: '토큰 다시 입력' }))
    expect(screen.getByText(/관리자 토큰을 저장하면/)).toBeInTheDocument()
  })
})
