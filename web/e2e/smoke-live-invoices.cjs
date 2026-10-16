// Live invoice-controls smoke test. Only the stateless analyze POST is allowed.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')

const args = process.argv.slice(2)
const base = (args.find((arg) => !arg.startsWith('--')) ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const screenshots = args.includes('--screenshots')
const screenshotDir = path.resolve(__dirname, '../../outputs/playwright/live-invoice-demo')
const diagnostics = { browserErrors: [], failedRequests: [], unexpectedNonGet: [], analyzePosts: 0 }

async function getJson(route) {
  const response = await fetch(new URL(route, base), { method: 'GET', redirect: 'error', signal: AbortSignal.timeout(15_000) })
  if (!response.ok) throw new Error(`${route}: HTTP ${response.status} ${await response.text()}`)
  return response.json()
}

async function analyze(payload) {
  const response = await fetch(new URL('/api/invoice-controls/analyze', base), {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(payload),
    redirect: 'error', signal: AbortSignal.timeout(15_000),
  })
  if (!response.ok) throw new Error(`analyze: HTTP ${response.status} ${await response.text()}`)
  return response.json()
}

function findingCodes(result) { return result.findings.map((item) => item.code) }

async function main() {
  const envelope = await getJson('/api/invoice-controls/examples')
  assert.ok(Array.isArray(envelope.items))
  const ids = ['normal', 'total', 'quantity', 'duplicate', 'price', 'receipt']
  assert.deepEqual(envelope.items.map((item) => item.id), ids)
  const api = {}
  for (const item of envelope.items) {
    const result = await analyze(item.payload)
    assert.equal(result.system2_used, false)
    assert.equal(result.precision, null)
    assert.equal(result.recall, null)
    assert.match(result.engine_sha256, /^[0-9a-f]{64}$/)
    api[item.id] = { decision: result.decision, codes: findingCodes(result), history_records: result.history_records }
  }
  assert.deepEqual(api.normal.codes, [])
  assert.ok(api.total.codes.includes('TOTAL_MISMATCH'))
  assert.ok(api.quantity.codes.includes('LINE_AMOUNT_MISMATCH'))
  assert.ok(api.duplicate.codes.includes('DUPLICATE_INVOICE'))
  assert.ok(api.price.codes.includes('PRICE_VARIANCE'))
  assert.ok(api.receipt.codes.includes('QUANTITY_EXCEEDS_RECEIPT'))
  assert.equal(api.duplicate.history_records, 1)

  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1100 }, locale: 'tr-TR', serviceWorkers: 'block' })
  let expected422 = false
  let staleAbortExpected = false
  await context.route('**/*', (route) => {
    const request = route.request()
    const pathname = new URL(request.url()).pathname
    if (request.method() === 'GET') return route.continue()
    if (request.method() === 'POST' && pathname === '/api/invoice-controls/analyze') {
      diagnostics.analyzePosts += 1
      return route.continue()
    }
    diagnostics.unexpectedNonGet.push(`${request.method()} ${request.url()}`)
    return route.abort('blockedbyclient')
  })
  const page = await context.newPage()
  page.setDefaultTimeout(12_000)
  page.on('pageerror', (error) => diagnostics.browserErrors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error' && !(expected422 && message.text().includes('422'))) diagnostics.browserErrors.push(message.text())
  })
  page.on('requestfailed', (request) => {
    const expectedStaleAbort = staleAbortExpected && request.url().includes('/api/invoice-controls/analyze')
      && request.failure()?.errorText === 'net::ERR_ABORTED'
    if (!expectedStaleAbort) diagnostics.failedRequests.push(`${request.url()} ${request.failure()?.errorText}`)
  })
  try {
    await page.goto(`${base}/etiketli-faturalar`, { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Etiketli fatura deneyi', exact: true }).waitFor()
    await page.getByText('Fatura üzerinde canlı kural denemesi', { exact: true }).waitFor()
    const exampleSelect = page.getByRole('combobox', { name: 'Başlangıç örneği' })
    await exampleSelect.click()
    await page.getByRole('option', { name: 'Tutarlı fatura', exact: true }).click()
    await page.getByRole('button', { name: 'Kontrolleri çalıştır', exact: true }).click()
    const normalResult = page.getByRole('heading', { name: 'Tanımlı kontrollerde bulgu yok', exact: true })
    await normalResult.waitFor()
    await page.getByText('İşlenen geçmiş kayıt: 0 · System 2: kullanılmadı · Precision/recall: ölçülmedi', { exact: true }).waitFor()
    if (screenshots) {
      fs.mkdirSync(screenshotDir, { recursive: true })
      await page.screenshot({ path: path.join(screenshotDir, 'desktop.png'), fullPage: false })
    }

    const total = page.getByRole('textbox', { name: 'Fatura genel toplamı' })
    await total.fill('1800')
    assert.equal(await normalResult.count(), 0, 'edit clears the previous result immediately')
    await page.getByRole('button', { name: 'Kontrolleri çalıştır', exact: true }).click()
    await page.getByText('(TOTAL_MISMATCH)', { exact: false }).waitFor()
    const totalFinding = page.getByText('(TOTAL_MISMATCH)', { exact: false }).locator('xpath=ancestor::li[1]')
    await totalFinding.getByText('Genel toplam uyuşmuyor', { exact: false }).waitFor()
    assert.match(await totalFinding.innerText(), /1800/)
    assert.match(await totalFinding.innerText(), /1200/)
    await total.fill('1200')
    assert.equal(await page.getByText('(TOTAL_MISMATCH)', { exact: false }).count(), 0)
    await page.getByRole('button', { name: 'Kontrolleri çalıştır', exact: true }).click()
    await normalResult.waitFor()

    await exampleSelect.click()
    await page.getByRole('option', { name: 'Tekrar gönderilen fatura', exact: true }).click()
    await page.getByRole('button', { name: 'Kontrolleri çalıştır', exact: true }).click()
    await page.getByText('(DUPLICATE_INVOICE)', { exact: false }).waitFor()
    await page.getByText('İşlenen geçmiş kayıt: 1 · System 2: kullanılmadı · Precision/recall: ölçülmedi', { exact: true }).waitFor()

    await page.getByRole('combobox', { name: 'Kontrol kapsamı' }).click()
    await page.getByRole('option', { name: 'Satın alma siparişi eşleştirme', exact: true }).click()
    await exampleSelect.click()
    await page.getByRole('option', { name: 'Sipariş fiyatı farkı', exact: true }).click()
    await page.getByRole('button', { name: 'Kontrolleri çalıştır', exact: true }).click()
    await page.getByText('(PRICE_VARIANCE)', { exact: false }).waitFor()
    await page.getByRole('combobox', { name: 'Kontrol kapsamı' }).click()
    await page.getByRole('option', { name: 'Fatura aritmetiği ve geçmiş mükerrerlik', exact: true }).click()
    await page.getByText('Sipariş, sevkiyat ve mal kabul eşleştirmesi kapsam dışıdır.', { exact: true }).waitFor()
    await page.getByRole('button', { name: 'Kontrolleri çalıştır', exact: true }).click()
    await page.getByRole('heading', { name: 'Tanımlı kontrollerde bulgu yok', exact: true }).waitFor()
    assert.equal(await page.getByText('(PRICE_VARIANCE)', { exact: false }).count(), 0,
      'scope change removes purchase context and clears the old result')

    // Server-side extra-field rejection and malformed JSON disable the submit action.
    await page.getByRole('button', { name: 'JSON’u düzenle', exact: true }).click()
    const json = page.getByRole('textbox', { name: 'Tam istek JSON’u' })
    const validDraft = JSON.parse(await json.inputValue())
    validDraft.expected_decision = 'auto_approve'
    await json.fill(JSON.stringify(validDraft))
    expected422 = true
    await page.getByRole('button', { name: 'Kontrolleri çalıştır', exact: true }).click()
    await page.getByRole('alert').filter({ hasText: /extra|fazla|ek alan/i }).waitFor()
    expected422 = false
    await json.fill('{broken')
    await page.getByRole('alert').filter({ hasText: /JSON geçerli olana dek analiz devre dışıdır/ }).waitFor()
    assert.equal(await page.getByRole('button', { name: 'Kontrolleri çalıştır', exact: true }).isDisabled(), true)
    assert.equal(await page.getByRole('button', { name: 'Form görünümüne dön', exact: true }).isDisabled(), true)
    await exampleSelect.click()
    await page.getByRole('option', { name: 'Tutarlı fatura', exact: true }).click()
    await page.getByRole('button', { name: 'Form görünümüne dön', exact: true }).click()

    // Hold a genuine response until after an edit, then ensure its result stays suppressed.
    let releaseHeld
    let heldResponse
    let reachedAnalyze
    const analyzeReached = new Promise((resolve) => { reachedAnalyze = resolve })
    await page.route('**/api/invoice-controls/analyze', async (route) => {
      try {
        heldResponse = await route.fetch()
        reachedAnalyze()
        await new Promise((resolve) => { releaseHeld = resolve })
        await route.fulfill({ response: heldResponse })
      } catch (error) {
        if (!route.request().failure()) throw error
      }
    })
    releaseHeld = () => {}
    staleAbortExpected = true
    await page.getByRole('button', { name: 'Kontrolleri çalıştır', exact: true }).click()
    await Promise.race([analyzeReached, new Promise((_, reject) => setTimeout(() => reject(new Error('held analyze did not reach server')), 5000))])
    await total.fill('1300')
    releaseHeld()
    await page.waitForTimeout(250)
    staleAbortExpected = false
    assert.equal(await page.getByText('Kontrol sonucu · fatura', { exact: true }).count(), 0,
      'editing after request start suppresses stale response')
    await page.unroute('**/api/invoice-controls/analyze')

    await page.setViewportSize({ width: 390, height: 844 })
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const dimensions = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, body: document.body.scrollWidth }))
    assert.ok(dimensions.document <= dimensions.viewport + 2 && dimensions.body <= dimensions.viewport + 2,
      `390px overflow: ${JSON.stringify(dimensions)}`)
    if (screenshots) await page.screenshot({ path: path.join(screenshotDir, 'mobile-390.png'), fullPage: false })

    assert.deepEqual(diagnostics.unexpectedNonGet, [])
    assert.deepEqual(diagnostics.browserErrors, [])
    assert.deepEqual(diagnostics.failedRequests, [])
    assert.ok(diagnostics.analyzePosts >= 7)
    return { ok: true, script: 'smoke-live-invoices', examples: ids, api_codes: api,
      null_metrics_and_no_system2: true, live_total_duplicate_scope_json_and_stale_response: true,
      mobile_width: dimensions.viewport, document_width: dimensions.document, body_width: dimensions.body,
      browser_errors: diagnostics.browserErrors.length, unexpected_non_get: diagnostics.unexpectedNonGet.length,
      analyze_posts: diagnostics.analyzePosts, failed_requests: diagnostics.failedRequests.length,
      screenshots: screenshots ? screenshotDir : null }
  } finally {
    await browser.close()
  }
}

main().then((result) => process.stdout.write(JSON.stringify(result) + '\n')).catch((error) => {
  process.stderr.write(JSON.stringify({ ok: false, script: 'smoke-live-invoices', error: error.stack ?? String(error), diagnostics }) + '\n')
  process.exitCode = 1
})
