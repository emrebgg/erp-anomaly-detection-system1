// GET-only end-to-end check for the frozen real-sales invoice review surface.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')

const args = process.argv.slice(2)
const base = (args.find((arg) => !arg.startsWith('--')) ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const version = args.find((arg) => arg.startsWith('--version='))?.split('=')[1] ?? 'v2'
assert.ok(['v1', 'v2', 'v3'].includes(version), 'version must be v1, v2 or v3')
const api = (path) => `${path}${path.includes('?') ? '&' : '?'}version=${version}`
const screenshots = args.includes('--screenshots')
const screenshotDir = path.resolve(__dirname, '../../outputs/playwright', `sales-invoices-${version}`)
const diagnostics = { browserErrors: [], failedRequests: [], nonGetRequests: [] }

async function getJson(path) {
  const response = await fetch(new URL(path, base), { method: 'GET', redirect: 'error', signal: AbortSignal.timeout(120_000) })
  if (response.status !== 200) {
    const body = await response.text()
    throw new Error(`${path}: HTTP ${response.status} ${body}`)
  }
  return response.json()
}

async function main() {
  const report = await getJson(api('/api/sales-invoices/report'))
  assert.match(report.analysis_id, /^[0-9a-f]{64}$/)
  assert.equal(report.source_integrity_verified, true)
  assert.equal(report.real_precision, null)
  assert.equal(report.real_recall, null)
  assert.equal(report.system2_used, false)
  assert.equal(report.version ?? 'v1', version)
  if (version !== 'v1') { assert.equal(report.prior_test_seen, true); assert.equal(report.independent_test, false); assert.equal(report.real_precision, null) }
  if (version === 'v3') {
    assert.equal(report.price_context_experiment.primary_model, 'supported_levels')
    assert.equal(report.price_context_experiment.primary_budget, 0.01)
    assert.equal(report.price_context_experiment.models.length, 2)
    const primary = report.price_context_experiment.models.find((model) => model.name === 'supported_levels')
    const point = primary.operating_points.find((value) => value.budget === 0.01)
    const priceQueue = await getJson(api('/api/sales-invoices/candidates?channel=price_context'))
    assert.equal(priceQueue.total, point.test_price_alerts)
    const priceEvidence = await getJson(api(`/api/sales-invoices/documents/${priceQueue.items[0].invoice_id}/evidence`))
    assert.ok(priceEvidence.lines.some((line) => line.price_context_flag && line.is_focused))
    assert.ok(priceEvidence.lines[0].is_focused)
    const unsupported = await getJson(api('/api/sales-invoices/documents/581483/evidence'))
    assert.equal(unsupported.lines[0].price_supported, false)
    assert.equal(unsupported.lines[0].context_price, null)
    assert.equal(unsupported.lines[0].price_context_threshold, null)
  }
  assert.equal(report.dataset.currency, 'GBP')
  assert.ok(report.population.invoices > 0 && report.population.rows > 0)
  const query = (options = {}) => new URLSearchParams({ version, partition: 'test', channel: 'all', q: '', page: '1', page_size: '25', ...options })
  const first = await getJson(`/api/sales-invoices/candidates?${query()}`)
  assert.equal(first.page, 1)
  assert.equal(first.page_size, 25)
  assert.ok(first.total > 0, 'test partition has at least one review candidate')
  assert.ok(first.items.length > 0)
  const item = first.items[0]
  assert.equal(item.partition, 'test')
  assert.equal(typeof item.flagged, 'boolean')
  assert.ok(Array.isArray(item.findings) && Array.isArray(item.channels))
  if (first.total > first.page_size) {
    const second = await getJson(`/api/sales-invoices/candidates?${query({ page: '2' })}`)
    assert.equal(second.page, 2)
    assert.notEqual(second.items[0].invoice_id, item.invoice_id)
  }
  const chosenChannel = item.channels[0] ?? 'all'
  const filtered = await getJson(`/api/sales-invoices/candidates?${query({ channel: chosenChannel })}`)
  assert.ok(filtered.items.every((candidate) => candidate.channels.includes(chosenChannel)))
  const evidence = await getJson(api(`/api/sales-invoices/documents/${encodeURIComponent(item.invoice_id)}/evidence`))
  assert.equal(evidence.invoice_id, item.invoice_id)
  assert.equal(evidence.fraud_confirmed, false)
  assert.equal(evidence.legal_violation_confirmed, false)
  assert.equal(evidence.real_precision, null)
  assert.equal(evidence.real_recall, null)
  if (version !== 'v1') assert.ok(evidence.company_context && evidence.company_context.matches.length <= 100)
  assert.ok(evidence.lines.length <= 100)
  const lineCsvResponse = await fetch(new URL(api(`/api/sales-invoices/documents/${encodeURIComponent(item.invoice_id)}/lines.csv`), base))
  assert.equal(lineCsvResponse.status, 200)
  assert.match(lineCsvResponse.headers.get('content-type') ?? '', /text\/csv/)
  const lineCsv = await lineCsvResponse.text()
  const lineHeaders = lineCsv.split(/\r?\n/, 1)[0].split(',')
  assert.ok(lineHeaders.includes('row_id') && lineHeaders.includes('invoice_id'), `line CSV headers: ${lineHeaders.join(',')}`)
  const fullCsvResponse = await fetch(new URL(api('/api/sales-invoices/export.csv'), base))
  assert.equal(fullCsvResponse.status, 200)
  assert.match(await fullCsvResponse.text(), /invoice_id/)
  const controlled = await getJson(api('/api/sales-invoices/controlled-report'))
  assert.equal(controlled.target_definition, 'injected_change_present')
  assert.equal(controlled.real_precision, null)
  assert.equal(controlled.real_recall, null)
  assert.ok(controlled.scenarios.length > 0)
  const reviewSample = await getJson(api('/api/sales-invoices/review-sample'))
  assert.equal(reviewSample.analysis_id, report.analysis_id)
  assert.ok(reviewSample.total > 0 && reviewSample.items.length > 0)
  assert.deepEqual(Object.keys(reviewSample.items[0]), ['invoice_id'])
  assert.doesNotMatch(JSON.stringify(reviewSample), /stratum|score|candidate|findings/i)
  const blind = await getJson(api(`/api/sales-invoices/review-sample/${encodeURIComponent(reviewSample.items[0].invoice_id)}/evidence`))
  assert.deepEqual(Object.keys(blind).sort(), ['analysis_id', 'header', 'invoice_id', 'line_total', 'lines'].sort())
  assert.deepEqual(Object.keys(blind.header).sort(), ['country', 'customer_id', 'invoice_date', 'invoice_id', 'line_count', 'total_gbp'].sort())
  for (const line of blind.lines) assert.deepEqual(Object.keys(line).sort(), ['country', 'customer_id', 'description', 'invoice_date', 'invoice_id', 'quantity', 'row_id', 'source_row', 'source_sheet', 'stock_code', 'unit_price'].sort())
  const reviewTemplateResponse = await fetch(new URL(api('/api/sales-invoices/review-template.csv'), base))
  assert.equal(reviewTemplateResponse.status, 200)
  assert.equal((await reviewTemplateResponse.text()).split(/\r?\n/, 1)[0], 'analysis_id,invoice_id,label,reviewer_id,note')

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
    await page.goto(`${base}/satis-faturalari?version=${version}`, { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Satış faturaları', exact: true }).waitFor()
    await page.getByText('Gerçek hile etiketleri yok', { exact: true }).waitFor()
    await page.getByText(`Analiz: ${report.analysis_id}`, { exact: true }).waitFor()
    if (version === 'v3') {
      const comparison = page.getByText('Fiyat bağlamı modelleri · geliştirme karşılaştırması', { exact: true })
      await comparison.waitFor()
      if (screenshots) {
        fs.mkdirSync(screenshotDir, { recursive: true })
        await comparison.evaluate((element) => element.scrollIntoView({ block: 'start' }))
        await page.evaluate(() => window.scrollBy(0, -90))
        await page.screenshot({ path: path.join(screenshotDir, 'price-context.png'), fullPage: false })
      }
    }
    const invoiceButton = page.getByRole('button', { name: new RegExp(`Fatura ${item.invoice_id}`) }).first()
    await invoiceButton.waitFor()
    await page.getByRole('textbox', { name: 'Fatura numarasıyla kanıt aç' }).fill(item.invoice_id)
    await page.getByRole('button', { name: 'Faturayı aç', exact: true }).click()
    await page.getByText(`Kanıt · ${item.invoice_id}`, { exact: true }).waitFor()
    await page.getByText(/Ürün satırları ·/).waitFor()
    await page.getByRole('link', { name: /Satır CSV'sini indir/ }).waitFor()
    if (screenshots) {
      fs.mkdirSync(screenshotDir, { recursive: true })
      await page.getByText('Gerçek fatura inceleme kuyruğu', { exact: true }).evaluate((element) => element.scrollIntoView({ block: 'start' }))
      await page.evaluate(() => window.scrollBy(0, -90))
      await page.screenshot({ path: path.join(screenshotDir, 'desktop.png'), fullPage: false })
    }
    assert.equal(await page.getByText('İnceleme bulguları', { exact: true }).count(), 1, 'findings appear once')
    if (first.total > first.page_size) {
      await page.getByRole('button', { name: 'Sonraki sayfa' }).click()
      await page.getByText(/26–/).waitFor()
    }
    const blindSelector = page.getByRole('combobox', { name: 'Kör inceleme faturası' })
    await blindSelector.click()
    await page.getByRole('option', { name: `Fatura ${reviewSample.items[0].invoice_id}`, exact: true }).click()
    await page.getByText(`Puan içermeyen kaynak kanıtı · ${reviewSample.items[0].invoice_id}`, { exact: true }).waitFor()
    await page.getByRole('link', { name: /Boş etiket şablonunu indir/ }).waitFor()
    await page.setViewportSize({ width: 390, height: 844 })
    await page.getByText('Gerçek fatura inceleme kuyruğu', { exact: true }).evaluate((element) => element.scrollIntoView({ block: 'start' }))
    await page.evaluate(() => window.scrollBy(0, -90))
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const dimensions = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, body: document.body.scrollWidth }))
    assert.ok(dimensions.document <= dimensions.viewport + 2 && dimensions.body <= dimensions.viewport + 2, `390px overflow: ${JSON.stringify(dimensions)}`)
    if (screenshots) await page.screenshot({ path: path.join(screenshotDir, 'mobile-390.png'), fullPage: false })

    inducedFailure = true
    await page.route('**/api/sales-invoices/report*', (route) => route.fulfill({
      status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled sales invoice smoke failure' }),
    }))
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByText(/controlled sales invoice smoke failure/).waitFor()
    assert.equal(await page.getByRole('heading', { name: 'Satış faturaları', exact: true }).count(), 0, 'failed source verification hides previous report and invoice queue')
    await page.unroute('**/api/sales-invoices/report*')
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Satış faturaları', exact: true }).waitFor()
    assert.deepEqual(diagnostics.nonGetRequests, [])
    assert.deepEqual(diagnostics.browserErrors, [])
    assert.deepEqual(diagnostics.failedRequests, [])
  } finally {
    await browser.close()
  }
  return { ok: true, script: 'smoke-sales-invoices', version, analysis_id: report.analysis_id,
    candidate_count: first.total, evidence_invoice: item.invoice_id, page_two_checked: first.total > first.page_size,
    channel_filter: chosenChannel, evidence_line_count: evidence.line_total, csv_exports: 2,
    blind_review_ids: reviewSample.total, blind_evidence_line_count: blind.line_total,
    mobile_width: 390, report_failure_hides_old_data: true, api_gets_only: true,
    browser_errors: diagnostics.browserErrors.length, non_get_requests: diagnostics.nonGetRequests.length,
    screenshots: screenshots ? screenshotDir : null }
}

main().then((result) => process.stdout.write(JSON.stringify(result) + '\n')).catch((error) => {
  process.stderr.write(JSON.stringify({ ok: false, script: 'smoke-sales-invoices', error: error.stack ?? String(error), diagnostics }) + '\n')
  process.exitCode = 1
})
