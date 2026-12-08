import { type APIRequestContext, expect, type Page, test } from '@playwright/test'

// 3분 데모 흐름 전체(docs/demo.md). 가짜 LLM 모드(LLM_MODE=fake)와 실제 Ollama 모두에서 돈다.
const ADMIN_TOKEN = process.env.E2E_ADMIN_TOKEN ?? 'change-me-admin'
const STUDENT = { no: '2026000001', name: '김자리' }
const SHOTS = process.env.E2E_SCREENSHOTS

function seoulToday(): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Seoul' }).format(new Date())
}

/** 시연 데이터를 지우고 오늘 14:00 무렵, 창가·콘센트 빈자리가 있는 시각으로 시계를 맞춘다. */
async function prepare(request: APIRequestContext) {
  expect((await request.post('/api/demo/reset')).ok()).toBe(true)
  for (const time of ['14:00', '14:30', '15:00', '15:30', '16:00']) {
    const moved = await request.post('/api/demo/clock', {
      data: { set_to: `${seoulToday()}T${time}:00+09:00` },
    })
    expect(moved.ok()).toBe(true)
    const seats = await (await request.get('/api/seats/available?window=true&outlet=true')).json()
    if (seats.matched_count > 0) return
  }
  throw new Error('창가·콘센트 빈자리가 있는 시연 시각을 찾지 못했습니다.')
}

/** E2E_SCREENSHOTS 폴더가 주어지면 단계 화면을 남긴다(시연 기록용). */
async function shot(page: Page, name: string) {
  if (!SHOTS) return
  // 토스트가 아래에서 올라오는 애니메이션이 끝난 뒤 찍는다.
  await page.waitForTimeout(600)
  await page.screenshot({ path: `${SHOTS}/${name}.png` })
}

async function openDemoTools(page: Page) {
  await page.getByRole('button', { name: /시연 도구 열기/ }).click()
  return page.getByRole('dialog', { name: '시연 도구' })
}

async function closeSheet(page: Page) {
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
}

async function tab(page: Page, name: '홈' | '배치도' | '챗봇' | '내 이용') {
  await page.getByRole('navigation', { name: '주 메뉴' }).getByRole('link', { name }).click()
}

test('3분 데모: 챗봇 추천부터 시험기간 전환과 반납까지', async ({ page, request }) => {
  await prepare(request)
  await page.goto('/')
  await expect(page.getByText('평시', { exact: true })).toBeVisible()

  // 학번·이름 간이 식별
  await page.getByRole('button', { name: '학번·이름 입력' }).click()
  await page.getByRole('textbox', { name: '학번' }).fill(STUDENT.no)
  await page.getByRole('textbox', { name: '이름' }).fill(STUDENT.name)
  await page.getByRole('button', { name: '저장' }).click()
  await expect(page.getByRole('button', { name: `${STUDENT.name} 학번·이름 바꾸기` })).toBeVisible()

  // 0:00~1:00 챗봇 추천 + [문서 2] 인용 → '배정 완료' → 토스트·배지·타이머
  await tab(page, '챗봇')
  await page.getByRole('button', { name: '창가·콘센트 빈자리, 연장 규정' }).click()
  const conversation = page.getByRole('list', { name: '대화' })
  await expect(conversation.getByText(/\[문서 2 §3\]/)).toBeVisible()
  const cards = conversation.getByRole('list', { name: '추천 좌석' })
  const firstSeat = cards.getByRole('button', { name: /번 배정 완료 안내$/ }).first()
  const seatNo = (await firstSeat.getAttribute('aria-label'))!.split('번')[0]
  await shot(page, '01-recommendation')
  await firstSeat.click()
  await page.getByRole('dialog', { name: `${seatNo}번` }).getByRole('button', { name: '배정 완료' }).click()
  await expect(page.getByText('배정 완료를 기록했습니다')).toBeVisible()
  await expect(page.getByRole('button', { name: /^알림, 읽지 않음 1건$/ })).toBeVisible()
  await shot(page, '02-assigned')

  // 1:00~2:00 다시 '배정 완료' → 409 안내
  await firstSeat.click()
  const again = page.getByRole('dialog', { name: `${seatNo}번` })
  await again.getByRole('button', { name: '배정 완료' }).click()
  await expect(again.getByRole('alert')).toContainText(`이미 ${seatNo}번 좌석 이용 기록이 있습니다`)
  await expect(again.getByRole('link', { name: '내 이용에서 확인' })).toBeVisible()
  await shot(page, '03-already-recorded')
  await closeSheet(page)

  await tab(page, '내 이용')
  await expect(page.getByRole('heading', { name: `${seatNo}번` })).toBeVisible()
  await expect(page.getByText(/^[34]:\d\d:\d\d$/)).toBeVisible()

  // 시연 시계 +10분 → 입실 확인 알림
  let tools = await openDemoTools(page)
  await tools.getByRole('button', { name: '+10분' }).click()
  await expect(tools.getByRole('status')).toContainText('입실 확인 알림 1건')
  await closeSheet(page)
  await expect(page.getByText('학교 앱에서 입실 확인을 해 주세요')).toBeVisible()
  await shot(page, '04-checkin-reminder')

  // 종료 30분 전으로 → 종료 예고 → '연장 완료' → 이전 예고 효력 상실, 새 종료 시각
  tools = await openDemoTools(page)
  await tools.getByRole('button', { name: '종료 30분 전으로' }).click()
  await expect(tools.getByRole('status')).toContainText('종료 예고 1건')
  await closeSheet(page)
  await expect(page.getByText(/에 이용이 끝납니다$/)).toBeVisible()
  await page.getByRole('button', { name: '연장 완료' }).click()
  await expect(page.getByText(/^새 종료 시각은 .+입니다\.$/)).toBeVisible()
  await expect(page.getByText('연장 횟수').locator('..')).toContainText('1 / 2회')
  await shot(page, '05-extended')

  await page.getByRole('button', { name: /^알림/ }).click()
  const inbox = page.getByRole('dialog', { name: '알림함' })
  await expect(inbox.getByText('지난 알림').first()).toBeVisible()
  await shot(page, '06-inbox')
  await closeSheet(page)

  // 2:00~3:00 관리자 화면에서 오늘부터 시험기간 등록 → 홈 배지 '24시간 개방'
  await page.goto('/admin')
  await page.getByLabel('관리자 토큰').fill(ADMIN_TOKEN)
  await page.getByRole('button', { name: '저장' }).click()
  await expect(page.getByText(/등록된 시험기간이 없습니다/)).toBeVisible()
  await page.getByRole('button', { name: '시험기간 등록' }).click()
  await expect(page.getByText(/을 시험기간으로 등록했습니다\./)).toBeVisible()
  await shot(page, '07-exam-period')

  await tab(page, '홈')
  await expect(page.getByText('시험기간 24시간 개방')).toBeVisible()
  await shot(page, '08-home-exam-mode')

  // 챗봇 "오늘 몇 시까지 해?" → 시험기간 기준 답변
  await tab(page, '챗봇')
  await page.getByRole('button', { name: '오늘 운영시간' }).click()
  await expect(page.getByText(/등록된 시험기간이라 자정을 넘어 연속 개방합니다/)).toBeVisible()
  await shot(page, '09-chat-hours')

  // '반납 완료'
  await tab(page, '내 이용')
  await page.getByRole('button', { name: '반납 완료' }).click()
  await expect(page.getByText('반납을 기록했습니다.')).toBeVisible()
  await expect(page.getByText('이용 중인 좌석이 없습니다.')).toBeVisible()
  await shot(page, '10-returned')
})

test('배치도: 학교 앱 번호 190석과 창가 조건', async ({ page, request }) => {
  await prepare(request)
  await page.goto('/map')
  await expect(page.getByText(/^빈자리\s+\d+\s+\/\s*전체 190석$/)).toBeVisible()
  await expect(page.getByText('전 좌석 콘센트')).toBeVisible()
  await expect(page.getByRole('group', { name: '좌석 조건' }).getByRole('button')).toHaveText(['창가'])

  const map = page.getByRole('region', { name: '좌석 배치' })
  await expect(map.getByRole('button')).toHaveCount(190)
  // 좌석 배치도는 화면보다 넓어 상자 안에서만 스크롤하고, 페이지는 가로로 넘치지 않는다.
  expect(await map.evaluate((el) => el.scrollWidth > el.clientWidth)).toBe(true)
  expect(await page.locator('html').evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true)

  await page.getByRole('button', { name: '창가', exact: true }).click()
  const quick = page.getByRole('region', { name: '조건에 맞는 빈자리' })
  const first = quick.getByRole('button').first()
  const seatNo = (await first.textContent())!.replace('번', '')
  expect([...range(31, 48), ...range(99, 112)]).toContain(Number(seatNo))
  await map.getByRole('button', { name: `${seatNo}번 창가 빈자리` }).click()
  await expect(page.getByRole('dialog', { name: `${seatNo}번` })).toBeVisible()
})

function range(from: number, to: number) {
  return Array.from({ length: to - from + 1 }, (_, i) => from + i)
}
