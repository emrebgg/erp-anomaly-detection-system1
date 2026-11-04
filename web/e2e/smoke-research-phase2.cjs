// GET-only actual Edge validation of the completed phase-two research bundle.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8765').replace(/\/$/, '')

async function main() {
  const output = path.resolve(__dirname, '../../output/playwright/research-phase2')
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
  const errors = [], writes = []
  await context.route('**/*', route => {
    if (route.request().method() !== 'GET') { writes.push(route.request().method()); return route.abort() }
    return route.continue()
  })
  const page = await context.newPage()
  page.on('pageerror', error => errors.push(error.message))
  page.setDefaultTimeout(45000)
  try {
    const response = await context.request.get(`${base}/api/research/phase2`)
    assert.equal(response.status(), 200)
    const report = await response.json()
    assert.equal(report.version, 'research_phase2_v1')
    assert.equal(report.promoted, false)
    assert.equal(report.fits, 42)
    const template = await context.request.get(`${base}/api/research/phase2/review-template`)
    assert.equal(template.status(), 200)
    assert.match(await template.text(), /inclusion_probability/)
    await page.goto(`${base}/karsilastirmalar`)
    const result = page.getByTestId('phase2-results')
    await result.waitFor()
    await page.getByRole('heading', { name: 'DataCo · müşterileri ve dönemleri ayrılmış siparişler' }).waitFor()
    assert.equal(await result.locator('tbody tr').count(), 15) // 4 policies +5 robustness +2 EU +4 DataCo
    await page.getByLabel('Geçmişin durumu', { exact: true }).selectOption('full')
    await result.getByRole('row', { name: /^Standart CatBoost / }).getByText('85,07%', { exact: true }).waitFor()
    await page.getByLabel('Geçmişin durumu', { exact: true }).selectOption('missing')
    await result.getByText('79,20%', { exact: true }).waitFor()
    await page.getByLabel('Avrupa değerlendirme ayrımı', { exact: true }).selectOption('forward_time')
    await result.getByText('2018–2021 test bölümünde pozitif etiket yok.', { exact: false }).waitFor()
    await result.getByText('Ölçülemedi', { exact: true }).first().waitFor()
    await page.getByLabel('Avrupa değerlendirme ayrımı', { exact: true }).selectOption('supplier_cartel_components')
    await result.scrollIntoViewIfNeeded()
    await result.screenshot({ path: path.join(output, 'desktop-details.png') })
    await page.evaluate(() => { const r = document.querySelector('[data-testid="phase2-results"]').getBoundingClientRect(); window.scrollBy(0, r.top - 110) })
    await page.screenshot({ path: path.join(output, 'desktop.png') })
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
    await page.evaluate(() => { const r = document.querySelector('[data-testid="phase2-results"]').getBoundingClientRect(); window.scrollBy(0, r.top - 110) })
    await page.screenshot({ path: path.join(output, 'mobile.png') })
    await page.route('**/api/research/phase2', route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ...report, version: 'wrong_version' }) }))
    await page.reload()
    await page.getByText('İkinci tur sonuçlarının kapsamı doğrulanamadı.', { exact: true }).waitFor()
    assert.equal(await page.getByTestId('phase2-results').count(), 0)
    assert.deepEqual(errors, [])
    assert.deepEqual(writes, [])
    const verification = { date: '2026-10-21', actual_edge: true, desktop: true, mobile_width: 390,
      mobile_overflow: false, rows: 15, context_switch: true, temporal_null_metrics: true,
      template_download: true, invalid_version_hidden: true, api_writes: writes.length, page_errors: errors }
    fs.writeFileSync(path.join(output, 'verification.json'), JSON.stringify(verification, null, 2))
    console.log(JSON.stringify(verification))
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
