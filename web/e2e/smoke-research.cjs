// Actual Edge browser, GET-only research walkthrough; never writes annotations or submits invoices.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8000').replace(/\/$/, '')

async function main() {
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
  const failures = [], requests = [], errors = []
  await context.route('**/*', route => {
    const request = route.request()
    if (request.method() !== 'GET') {
      failures.push(request.method() + ' ' + request.url())
      return route.abort()
    }
    requests.push(new URL(request.url()).pathname)
    return route.continue()
  })
  const page = await context.newPage()
  page.setDefaultTimeout(45000)
  page.on('pageerror', error => errors.push(error.message))
  try {
    const data = {}
    for (const name of ['bidcorpus', 'general-benchmark', 'hospital-procurement']) {
      const response = await context.request.get(`${base}/api/research/${name}`)
      assert.equal(response.status(), 200)
      data[name] = await response.json()
    }
    assert.equal(data['general-benchmark'].runs.length, 30)
    assert.equal(data.bidcorpus.test.word_char_tfidf.documents, 182)
    assert.equal(data['hospital-procurement'].report.precision, null)
    await page.goto(`${base}/karsilastirmalar`)
    await page.getByRole('heading', { name: 'Veri setleriyle karşılaştırma', exact: true }).waitFor()
    await page.getByRole('row', { name: /Kelime temel modeli/ }).waitFor()
    await page.getByText('334', { exact: true }).waitFor()
    assert.equal(await page.getByRole('article').count(), 3)
    await page.getByRole('row', { name: /annthyroid/ }).waitFor()
    assert.equal(await page.getByRole('row', { name: /annthyroid/ }).count(), 1)
    await page.getByRole('button', { name: 'ADBench tarzı ayrım', exact: true }).click()
    assert.equal(await page.getByRole('button', { name: 'ADBench tarzı ayrım', exact: true }).getAttribute('aria-pressed'), 'true')
    await page.getByRole('button', { name: 'Tekrar grupları ayrı', exact: true }).click()
    await page.getByText('Tekrarlar ve %5 inceleme bütçesi', { exact: true }).click()
    assert.equal(await page.getByRole('row', { name: /annthyroid/ }).count(), 4)
    const output = path.resolve(__dirname, '../../outputs/playwright/research')
    fs.mkdirSync(output, { recursive: true })
    await page.screenshot({ path: path.join(output, 'desktop.png'), fullPage: true })
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
    await page.screenshot({ path: path.join(output, 'mobile.png'), fullPage: true })
    assert.ok(!requests.includes('/api/meta'), 'Research must be ledger-independent')
    await page.route('**/api/research/bidcorpus', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Source integrity failed for test' }) }))
    await page.reload()
    await page.getByText('Source integrity failed for test', { exact: false }).waitFor()
    assert.equal(await page.getByRole('row', { name: /Kelime temel modeli/ }).count(), 0)
    await page.getByText('334', { exact: true }).waitFor()
    assert.deepEqual(failures, [])
    assert.deepEqual(errors, [])
    console.log(JSON.stringify({ ok: true, actual_edge: true, read_only: true, ledger_independent: true,
      general_splits: 30, text_documents: 182, nhs_awards: 334, nhs_candidates: 3, mobile_no_overflow: true, failed_source_hidden: true }))
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
