// Real Edge + live review engine. Corrupt fixtures below test rejection only.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8775').replace(/\/$/, '')

async function main() {
  const output = path.resolve(__dirname, '../../output/playwright/procurement-project')
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  const page = await context.newPage(); page.setDefaultTimeout(45000)
  const errors = []; const reviews = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('request', r => { if (r.url().endsWith('/api/procurement-legal/review')) reviews.push(r.postDataJSON()) })
  try {
    await page.goto(`${base}/proje-ozeti`)
    await page.getByTestId('project-regression').waitFor()
    await page.getByTestId('project-demo').waitFor()
    assert.equal(reviews.length, 0, 'Opening meeting page must not run reviews/LLM')
    await page.getByRole('button', { name: 'Karşılaştırmayı çalıştır', exact: true }).click()
    const left = page.getByTestId('demo-outcome-0'), right = page.getByTestId('demo-outcome-1')
    await left.waitFor(); await right.waitFor()
    assert.ok((await left.innerText()).includes('İnceleme adayı'))
    assert.ok((await right.innerText()).includes('Kanıt eksik'))
    assert.ok((await left.innerText()).includes('Tarihsel hüküm doğrulanmadı'))

    await page.getByLabel('Karşılaştırma konusu', { exact: true }).selectOption('transaction-date')
    assert.equal(await left.count(), 0, 'Selection must hide previous comparison')
    await page.getByRole('button', { name: 'Karşılaştırmayı çalıştır', exact: true }).click()
    await right.waitFor()
    assert.ok((await left.innerText()).includes('800366.00'))
    assert.ok((await right.innerText()).includes('1021827.00'))
    assert.ok((await right.innerText()).includes('İşaret yok'))
    await page.screenshot({ path: path.join(output, 'project-desktop.png'), fullPage: true })
    const downloadWait = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Proje özetini indir', exact: true }).click()
    const download = await downloadWait
    const summaryPath = path.join(output, 'satinalma-proje-ozeti.md'); await download.saveAs(summaryPath)
    const summary = fs.readFileSync(summaryPath, 'utf8')
    for (const text of ['500.000', '11.250', '136/136', '18/18', 'Henüz', '5018']) {
      assert.ok(summary.toLowerCase().includes(text.toLowerCase()), `missing ${text}`)
    }
    assert.equal(reviews.length, 4, 'Export must not run a new analysis')
    // An exact variant must open and remain unexecuted until the user runs it.
    await right.getByRole('link', { name: 'Kayıtları ve dayanağı aç', exact: true }).click()
    assert.ok(page.url().includes('demo=transaction-date&variant=1'))
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).waitFor()
    assert.equal(await page.locator('#procurement-example').inputValue(), 'controlled-demo')
    assert.equal(reviews.length, 4)
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).click()
    await page.getByTestId('procurement-results').waitFor()
    assert.equal(reviews.at(-1).orders[0].date, '2026-02-01')

    await page.goto(`${base}/proje-ozeti`); await page.getByTestId('project-demo').waitFor()
    for (const [id, label] of [['scope', 'Kapsam dışında'], ['medical-basis', 'İşaret yok']]) {
      await page.getByLabel('Karşılaştırma konusu', { exact: true }).selectOption(id)
      await page.getByRole('button', { name: 'Karşılaştırmayı çalıştır', exact: true }).click()
      await right.waitFor()
      assert.ok((await left.innerText()).includes('İnceleme adayı'))
      assert.ok((await right.innerText()).includes(label))
    }
    assert.ok(reviews.every(r => r.provider === 'template' && !r.model_case))
    await page.goto(`${base}/satin-alma-inceleme?example=public_signals`)
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).waitFor()
    assert.equal(await page.locator('#procurement-example').inputValue(), 'public_signals')
    await page.goto(`${base}/satin-alma-inceleme?demo=scope&variant=2`)
    await page.getByRole('alert').filter({ hasText: 'örnek seçimi geçersiz' }).waitFor()

    const demosResponse = await context.request.get(`${base}/api/procurement-legal/demonstrations`)
    const corrupt = await demosResponse.json()
    corrupt.items[0].variants[1].input.invoices[0].amount = '999.00'
    await page.route('**/api/procurement-legal/demonstrations', r => r.fulfill({ json: corrupt }))
    await page.goto(`${base}/proje-ozeti`)
    await page.getByText('Gösterim örnekleri doğrulanamadı; eski sonuç gösterilmiyor.', { exact: true }).waitFor()
    assert.equal(await page.getByRole('button', { name: 'Karşılaştırmayı çalıştır', exact: true }).count(), 0)
    await page.unroute('**/api/procurement-legal/demonstrations')

    // Mobile and print use the same verified live data.
    await page.setViewportSize({ width: 390, height: 844 })
    await page.goto(`${base}/proje-ozeti`); await page.getByTestId('project-regression').waitFor()
    await page.getByTestId('project-demo').waitFor()
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1), false)
    await page.screenshot({ path: path.join(output, 'project-mobile.png'), fullPage: true })
    await page.emulateMedia({ media: 'print' })
    assert.equal(await page.getByRole('navigation', { name: 'Ana menü' }).isVisible(), false)
    assert.equal(await page.getByRole('button', { name: 'Proje özetini indir', exact: true }).isVisible(), false)
    assert.equal(await page.getByRole('heading', { name: 'Proje özeti', exact: true }).isVisible(), true)
    assert.deepEqual(errors, [])
    fs.writeFileSync(path.join(output, 'result.json'), JSON.stringify({ ok: true, errors, actual_review_requests: reviews.length, providers: [...new Set(reviews.map(r => r.provider))], synthetic_controlled_demos: true, independent_validation: false }, null, 2))
    console.log('procurement-project: PASS')
  } catch (e) {
    await page.screenshot({ path: path.join(output, 'failure.png'), fullPage: true }).catch(() => {})
    fs.writeFileSync(path.join(output, 'result.json'), JSON.stringify({ ok: false, error: String(e), errors }, null, 2)); throw e
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
