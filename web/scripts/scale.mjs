// Run after research_tools/stress_local_release.py has written peak-cases.json.
// Every mutation is confined to an explicitly selected isolated test service.
import assert from 'node:assert/strict'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE
const target = new URL(base)
assert(['127.0.0.1', 'localhost'].includes(target.hostname) && target.port !== '8780')
assert(process.env.TEST_STORAGE_PATH && process.env.SCALE_DATA)
const data = resolve(process.env.SCALE_DATA)
const out = resolve(process.env.OUTPUT || join(data, 'browser'))
await mkdir(out, { recursive: true })
const peaks = JSON.parse(await readFile(join(data, 'peak-cases.json'), 'utf8'))
const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined), headless: true })
const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', acceptDownloads: true })
await ctx.addInitScript(() => {
  localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 }))
  window.scaleLongTasks = []
  new PerformanceObserver((entries) => { for (const e of entries.getEntries()) window.scaleLongTasks.push(e.duration) }).observe({ entryTypes: ['longtask'] })
})
const page = await ctx.newPage()
page.setDefaultTimeout(180000)
const errors = [], external = [], checks = []
page.on('pageerror', e => errors.push(e.message))
await ctx.route('**/*', async route => {
  const u = route.request().url()
  if (/^https?:/.test(u) && new URL(u).origin !== target.origin) { external.push(u); await route.abort() }
  else await route.continue()
})
const routes = { procurement: '/satin-alma-inceleme', tender: '/ihale-inceleme', contract: '/sozlesme-inceleme', payment: '/odeme-mutabakat', budget: '/yillik-alim-siniri' }
const api = { procurement: '/api/procurement-legal', tender: '/api/operator/tenders', contract: '/api/operator/contracts', payment: '/api/operator/payments', budget: '/api/operator/budgets' }
try {
  const health = await (await ctx.request.get(base + '/api/operator/health')).json()
  assert.equal(resolve(health.storage_path).toLowerCase(), resolve(process.env.TEST_STORAGE_PATH).toLowerCase())
  for (const [module, saved] of Object.entries(peaks)) {
    let start = performance.now()
    await page.goto(base + '/dosyalar/' + saved.id)
    await page.getByRole('heading', { level: 1 }).filter({ hasText: 'SCALE-PEAK-' + module }).waitFor()
    assert.equal(await page.getByText('Çalışma alanı açılamadı.', { exact: true }).count(), 0)
    const openedMs = performance.now() - start
    const downloads = []
    for (const [label, ext] of [['PDF rapor', 'pdf'], ['Word rapor', 'docx'], ['Excel çalışma kitabı', 'xlsx']]) {
      start = performance.now()
      await page.locator('main').getByRole('button', { name: 'Dışa aktar', exact: true }).click()
      const pending = page.waitForEvent('download')
      await page.getByRole('menuitem', { name: label, exact: true }).click()
      const download = await pending
      assert.equal(await download.failure(), null)
      await download.saveAs(join(out, module + '.' + ext))
      downloads.push({ format: ext, ms: Math.round(performance.now() - start) })
    }
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false, module + ' saved view mobile overflow')
    await page.screenshot({ path: join(out, module + '-mobile.png') })
    await page.setViewportSize({ width: 1440, height: 1000 })
    checks.push({ module, check: 'maximum_saved_review_and_three_exports', opened_ms: Math.round(openedMs), downloads, passed: true })
    console.log(JSON.stringify(checks.at(-1)))
    await page.goto(base + routes[module])
    start = performance.now()
    const imported = page.waitForResponse(r => r.url().endsWith(api[module] + '/import-preview') && r.request().method() === 'POST')
    await page.locator('main input[type=file]').first().setInputFiles(join(data, module + '-import-input.json'))
    const response = await imported
    assert.equal(response.status(), 200, await response.text())
    // Requiring the review button to become usable includes client-side normalization/rendering.
    await page.locator('main').getByRole('button', { name: /^İncelemeyi başlat/ }).waitFor({ state: 'visible' })
    const inputMs = performance.now() - start
    const reviewed = page.waitForResponse(r => r.url().endsWith(api[module] + '/review') && r.request().method() === 'POST')
    await page.locator('main').getByRole('button', { name: /^İncelemeyi başlat/ }).click()
    const rr = await reviewed
    assert.equal(rr.status(), 200, await rr.text())
    await page.getByText('İnceleme tamamlandı', { exact: true }).waitFor()
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false, module + ' input mobile overflow')
    await page.setViewportSize({ width: 1440, height: 1000 })
    const longTasks = await page.evaluate(() => window.scaleLongTasks)
    checks.push({ module, check: 'large_import_and_real_review', input_ms: Math.round(inputMs), total_ms: Math.round(performance.now() - start), longest_main_thread_task_ms: Math.round(Math.max(0, ...longTasks)), passed: true })
    console.log(JSON.stringify(checks.at(-1)))
  }
  assert.deepEqual(errors, [])
  assert.deepEqual(external, [])
  await writeFile(join(out, 'summary.json'), JSON.stringify({ passed: true, checks, page_errors: errors, external_requests: external }, null, 2))
} catch (e) {
  await page.screenshot({ path: join(out, 'failure.png'), fullPage: true })
  await writeFile(join(out, 'failure.txt'), String(e) + '\n' + await page.locator('body').innerText())
  throw e
} finally { await browser.close() }
