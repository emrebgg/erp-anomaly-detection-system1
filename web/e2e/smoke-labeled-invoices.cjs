// GET-only smoke check for the synthetic labelled-invoice benchmark page.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')

const args = process.argv.slice(2)
const base = (args.find((arg) => !arg.startsWith('--')) ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const screenshots = args.includes('--screenshots')
const screenshotDir = path.resolve(__dirname, '../../outputs/playwright/invoice-benchmark')
const diagnostics = { browserErrors: [], failedRequests: [], nonGetRequests: [] }
const casesPath = (params = {}) => `/api/invoice-benchmark/cases?${new URLSearchParams({ outcome: 'all', q: '', page: '1', page_size: '20', ...params })}`

async function getJson(url) {
  const response = await fetch(new URL(url, base), { method: 'GET', redirect: 'error', signal: AbortSignal.timeout(120_000) })
  if (response.status !== 200) throw new Error(`${url}: HTTP ${response.status} ${await response.text()}`)
  return response.json()
}

async function main() {
  const report = await getJson('/api/invoice-benchmark/report')
  assert.match(report.analysis_id, /^[0-9a-f]{64}$/)
  assert.equal(report.selected_model, 'history_catboost_d6')
  assert.deepEqual([report.test_metrics.records, report.test_metrics.tp, report.test_metrics.fp,
    report.test_metrics.fn, report.test_metrics.tn], [20_000, 698, 10, 67, 19_225])
  assert.deepEqual([report.controls.records, report.controls.positives, report.controls.tp,
    report.controls.fp, report.controls.fn, report.controls.tn], [50, 20, 19, 0, 1, 30])
  assert.equal(report.controls.oracle_fields, true)
  assert.equal(report.controls.prior_examples_seen, true)

  const controls = await getJson('/api/invoice-benchmark/controls')
  assert.equal(controls.total, 50)
  assert.equal(controls.items.length, 50)
  assert.ok(controls.items.every((item) => item.invoice && Array.isArray(item.invoice.line_items)))
  const controlAnomaly = controls.items.find((item) => item.expected_decision !== 'auto_approve')
  assert.ok(controlAnomaly, 'the fixture page includes a non-auto-approve example')

  const expectedCounts = { tp: 698, fp: 10, fn: 67, tn: 19_225 }
  const representative = {}
  for (const outcome of Object.keys(expectedCounts)) {
    const first = await getJson(casesPath({ outcome, page_size: '1' }))
    assert.equal(first.total, expectedCounts[outcome], `${outcome} filtered count`)
    assert.equal(first.items.length, 1)
    assert.equal(first.items[0].outcome, outcome)
    const evidence = await getJson(`/api/invoice-benchmark/cases/${encodeURIComponent(first.items[0].transaction_id)}`)
    assert.equal(evidence.event.transaction_id, first.items[0].transaction_id)
    assert.equal(evidence.event.outcome, outcome)
    assert.equal(evidence.analysis_id, report.analysis_id)
    representative[outcome] = first.items[0]
  }
  const page2 = await getJson(casesPath({ page: '2' }))
  assert.equal(page2.page, 2)
  assert.equal(page2.page_size, 20)
  assert.notEqual(page2.items[0].transaction_id, (await getJson(casesPath())).items[0].transaction_id)
  const searched = await getJson(casesPath({ outcome: 'fn', q: representative.fn.invoice_id }))
  assert.ok(searched.total >= 1 && searched.items.every((item) => item.invoice_id.includes(representative.fn.invoice_id)))

  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
  let inducedFailure = false
  await context.route('**/*', (route) => {
    if (route.request().method() !== 'GET') {
      diagnostics.nonGetRequests.push(`${route.request().method()} ${route.request().url()}`)
      return route.abort('blockedbyclient')
    }
    return route.continue()
  })
  const page = await context.newPage()
  page.setDefaultTimeout(30_000)
  page.on('pageerror', (error) => diagnostics.browserErrors.push(error.message))
  page.on('console', (message) => { if (message.type() === 'error' && !inducedFailure) diagnostics.browserErrors.push(message.text()) })
  page.on('requestfailed', (request) => { if (request.failure()?.errorText !== 'net::ERR_ABORTED') diagnostics.failedRequests.push(request.url()) })
  try {
    await page.goto(`${base}/etiketli-faturalar`, { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Etiketli fatura deneyi', exact: true }).waitFor()
    await page.getByText('Sentetik veri · yayımlayıcı tarafından yerleştirilmiş etiketler', { exact: true }).waitFor()
    await page.getByText('50 sentetik örnek · temel iş kuralı uygunluğu', { exact: true }).waitFor()
    await page.getByText('V2 bu aynı 50 örnekteki hatalar görüldükten sonra geliştirildi.', { exact: false }).waitFor()
    await page.getByText('Dondurulmuş test sonucu · history_catboost_d6', { exact: true }).waitFor()
    await page.getByText('698', { exact: true }).first().waitFor()
    await page.getByText('Yakın tutarlı tekrar faturalar hâlâ zayıf alan.', { exact: false }).waitFor()
    if (screenshots) {
      fs.mkdirSync(screenshotDir, { recursive: true })
      await page.screenshot({ path: path.join(screenshotDir, 'desktop.png'), fullPage: false })
    }

    const anomalyButton = page.getByRole('button', { name: new RegExp(controlAnomaly.record_id) })
    await anomalyButton.click()
    await page.getByRole('table', { name: 'Fatura kalemleri' }).waitFor()
    await page.getByText('İş kuralı bulguları', { exact: true }).waitFor()
    await page.getByRole('button', { name: 'Sonraki sayfa' }).first().click()
    await page.getByText('11–20 / 50', { exact: true }).waitFor()

    const outcomeSelect = page.getByRole('combobox', { name: 'Model sonucu' })
    await outcomeSelect.click()
    await page.getByRole('option', { name: 'Kaçırılan pozitif · FN', exact: true }).click()
    await page.getByRole('row', { name: new RegExp(representative.fn.transaction_id) }).waitFor()
    const search = page.getByRole('textbox', { name: 'İşlem ara' })
    await search.fill(representative.fn.transaction_id)
    await page.getByRole('button', { name: 'Ara', exact: true }).click()
    await page.getByRole('row', { name: new RegExp(representative.fn.transaction_id) }).waitFor()
    await search.fill('')
    await page.getByRole('button', { name: 'Ara', exact: true }).click()
    await page.getByText('1–20 / 67', { exact: true }).waitFor()
    await page.getByRole('button', { name: 'Sonraki sayfa' }).last().click()
    await page.getByText('21–40 / 67', { exact: true }).waitFor()
    await page.setViewportSize({ width: 390, height: 844 })
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const dimensions = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, body: document.body.scrollWidth }))
    assert.ok(dimensions.document <= dimensions.viewport + 2 && dimensions.body <= dimensions.viewport + 2,
      `390px overflow: ${JSON.stringify(dimensions)}`)
    if (screenshots) await page.screenshot({ path: path.join(screenshotDir, 'mobile-390.png'), fullPage: false })

    inducedFailure = true
    await page.route('**/api/invoice-benchmark/report', (route) => route.fulfill({
      status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled invoice report smoke failure' }),
    }))
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByText(/controlled invoice report smoke failure/).waitFor()
    assert.equal(await page.getByText('Dondurulmuş test sonucu · history_catboost_d6', { exact: true }).count(), 0,
      'report failure hides stale metrics')
    assert.equal(await page.getByText('50 sentetik örnek · temel iş kuralı uygunluğu', { exact: true }).count(), 0,
      'report failure hides all report-backed sections')
    await page.unroute('**/api/invoice-benchmark/report')
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByText('Dondurulmuş test sonucu · history_catboost_d6', { exact: true }).waitFor()

    inducedFailure = true
    await page.route('**/api/invoice-benchmark/cases*', (route) => {
      if (new URL(route.request().url()).searchParams.get('outcome') === 'fn') {
        return route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled invoice cases smoke failure' }) })
      }
      return route.continue()
    })
    await outcomeSelect.click()
    await page.getByRole('option', { name: 'Doğru alarm · TP', exact: true }).click()
    const tpRow = page.getByRole('row', { name: new RegExp(representative.tp.transaction_id) })
    await tpRow.waitFor()
    await tpRow.getByRole('button').click()
    await page.getByText('Model girdileri', { exact: true }).waitFor()
    await page.getByRole('combobox', { name: 'Model sonucu' }).click()
    await page.getByRole('option', { name: 'Kaçırılan pozitif · FN', exact: true }).click()
    await page.getByText(/controlled invoice cases smoke failure/).waitFor()
    assert.equal(await page.getByRole('row', { name: new RegExp(representative.tp.transaction_id) }).count(), 0,
      'cases failure hides the previously rendered case row')
    await page.unroute('**/api/invoice-benchmark/cases*')
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Etiketli fatura deneyi', exact: true }).waitFor()
    await page.getByText('Dondurulmuş test sonucu · history_catboost_d6', { exact: true }).waitFor()
    assert.deepEqual(diagnostics.nonGetRequests, [])
    assert.deepEqual(diagnostics.browserErrors, [])
    assert.deepEqual(diagnostics.failedRequests, [])
  } finally {
    await browser.close()
  }
  return { ok: true, script: 'smoke-labeled-invoices', analysis_id: report.analysis_id,
    test: report.test_metrics, controls: { records: controls.total, synthetic_positives: report.controls.positives,
      oracle_fields: report.controls.oracle_fields, prior_examples_seen: report.controls.prior_examples_seen },
    api_outcome_filters: Object.keys(expectedCounts), api_pagination: true, evidence_per_outcome: true,
    controls_expansion_and_pagination: true, fn_filter_search_and_pagination: true, mobile_width: 390,
    report_failure_hides_old_data: true, cases_failure_hides_old_table: true,
    browser_errors: diagnostics.browserErrors.length, non_get_requests: diagnostics.nonGetRequests.length,
    failed_requests: diagnostics.failedRequests.length, screenshots: screenshots ? screenshotDir : null }
}

main().then((result) => process.stdout.write(JSON.stringify(result) + '\n')).catch((error) => {
  process.stderr.write(JSON.stringify({ ok: false, script: 'smoke-labeled-invoices', error: error.stack ?? String(error), diagnostics }) + '\n')
  process.exitCode = 1
})
