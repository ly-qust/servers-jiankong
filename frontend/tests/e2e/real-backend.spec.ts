import { expect, test } from '@playwright/test'

test('真实后端登录、指标接口与 WebSocket', async ({ page }, testInfo) => {
  const username = process.env.E2E_USERNAME
  const password = process.env.E2E_PASSWORD
  test.skip(!username || !password, 'Set E2E_USERNAME and E2E_PASSWORD to run the real integration')

  await page.goto('/overview')
  const loginButton = page.getByRole('button', { name: '登录' })
  await expect(loginButton).toBeVisible()
  await page.getByPlaceholder('用户名').fill(username!)
  await page.getByPlaceholder('密码').fill(password!)
  await loginButton.click()

  await expect(page).toHaveURL((url) => url.pathname === '/overview')
  await expect(page.getByRole('heading', { name: '系统总览' })).toBeVisible()
  await expect(page.getByText('实时', { exact: true })).toBeVisible({ timeout: 15_000 })

  const response = await page.request.get('/api/v1/metrics/current')
  expect(response.ok()).toBe(true)
  const metrics = (await response.json()) as Record<string, unknown>
  expect(metrics.collected_at).toBeTruthy()
  expect(metrics.cpu).toBeTruthy()
  expect(metrics.memory).toBeTruthy()

  const hasOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  )
  expect(hasOverflow).toBe(false)
  await page.screenshot({ path: testInfo.outputPath('real-overview.png'), fullPage: true })
})
