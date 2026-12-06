import { defineConfig, devices } from '@playwright/test'

// 3분 데모 E2E(ADR 0035). docker compose로 띄운 web(Nginx)을 모바일 뷰포트로 연다.
// 실행 전 준비: DEMO_MODE=true, ADMIN_TOKEN이 E2E_ADMIN_TOKEN과 같은 서버.
export default defineConfig({
  testDir: './e2e',
  timeout: 120_000,
  expect: { timeout: 20_000 },
  fullyParallel: false,
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://127.0.0.1:8080',
    locale: 'ko-KR',
    timezoneId: 'Asia/Seoul',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    // 시연 기록용: E2E_SCREENSHOTS를 주면 단계별 화면과 함께 영상도 남긴다(docs/demo.md).
    video: process.env.E2E_SCREENSHOTS ? 'on' : 'off',
  },
  projects: [{ name: 'mobile', use: { ...devices['Pixel 7'] } }],
})
