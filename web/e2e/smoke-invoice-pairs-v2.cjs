// GET-only check of the additive pair experiment, causal evidence and version isolation.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')

const args = process.argv.slice(2)
const base = (args.find((arg) => !arg.startsWith('--')) ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const screenshotDir = path.resolve(__dirname, '../../outputs/playwright/invoice-pairs-v2')
const diagnostics = { browserErrors: [], nonGetRequests: [] }
const family = 'T2_invoice_cycling'
async function getJson(endpoint) {
  const response = await fetch(new URL(endpoint, base), { signal: AbortSignal.timeout(120_000) })
  assert.equal(response.status, 200, `${endpoint}: ${response.status}`)
  return response.json()
}
async function main() {
  const report = await getJson('/api/invoice-benchmark/report?version=v2')
  const original = await getJson('/api/invoice-benchmark/report')
  assert.equal(report.version, 'v2')
  assert.equal(original.version, 'v1')
  assert.equal(report.parent_analysis_id, original.analysis_id)
  assert.equal(report.prior_test_seen, true)
  assert.equal(report.independent_test, false)
  assert.equal(report.replicas_used_for_selection, false)
  assert.equal(report.replicas_generated_after_freeze, true)
  assert.equal(report.feature_columns.length, 74)
  assert.equal(report.replications.length, 5)
  assert.deepEqual(report.replications.reduce((sum, item) => {
    const m = item.all_rows_metrics[report.selected_model]
    return sum.map((value, i) => value + [item.rows, item.positives, m.tp, m.fp, m.fn, m.tn][i])
  }, [0, 0, 0, 0, 0, 0]), [500_000, 7_500, 6_578, 495, 922, 492_005])
  const samples = {}
  for (const [outcome, count] of [['all', 62], ['tp', 42], ['fn', 20]]) {
    const cases = await getJson(`/api/invoice-benchmark/cases?version=v2&topology=${family}&outcome=${outcome}&page_size=1`)
    assert.equal(cases.total, count)
    assert.equal(cases.items[0].topology, family)
    samples[outcome] = cases.items[0]
  }
  const evidence = await getJson(`/api/invoice-benchmark/cases/${samples.tp.transaction_id}?version=v2`)
  assert.equal(evidence.analysis_id, report.analysis_id)
  assert.equal(Object.keys(evidence.features).length, 74)
  assert.equal(evidence.pair_reference.causal_earlier, true)
  assert.ok(evidence.pair_reference.age_days > 0)
  assert.ok(evidence.pair_reference.timestamp < Date.parse(evidence.event.datetime_utc + 'Z') / 1000)
  assert.equal(evidence.pair_reference.buyer_id, evidence.event.buyer_id)
  assert.equal(evidence.pair_reference.supplier_id, evidence.event.supplier_id)
  assert.equal('label' in evidence.pair_reference, false)
  assert.equal('topology' in evidence.pair_reference, false)

  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
  await context.route('**/*', (route) => {
    if (route.request().method() !== 'GET') {
      diagnostics.nonGetRequests.push(route.request().method() + ' ' + route.request().url())
      return route.abort('blockedbyclient')
    }
    return route.continue()
  })
  const page = await context.newPage()
  page.setDefaultTimeout(30_000)
  page.on('pageerror', (error) => diagnostics.browserErrors.push(error.message))
  try {
    await page.goto(`${base}/gercek-veri`, { waitUntil: 'domcontentloaded' })
    await page.getByText('Etiketsiz kaynak · ek süreç demosu', { exact: true }).waitFor()
    await page.getByRole('link', { name: 'Etiketli fatura deneyine geç', exact: true }).click()
    await page.waitForURL('**/etiketli-faturalar?version=v2#yeni-sentetik-aglar')
    await page.getByText('Ana çalışma · hazır etiketli fatura/işlem verisi', { exact: true }).waitFor()
    await page.getByText('V2 geliştirme deneyi · önceki test görüldü', { exact: true }).waitFor()
    const replicationHeading = page.getByText('Yeni sentetik ağlarda sabit model deneyi', { exact: true })
    await replicationHeading.waitFor()
    await page.getByText('5 / 500.000', { exact: true }).waitFor()
    await page.getByText('50 sentetik örnek · temel iş kuralı uygunluğu', { exact: true }).waitFor()
    await page.locator('#yeni-sentetik-aglar').evaluate((element) => element.scrollIntoView({ block: 'start' }))
    if (args.includes('--screenshots')) {
      fs.mkdirSync(screenshotDir, { recursive: true })
      await page.screenshot({ path: path.join(screenshotDir, 'replications-desktop.png') })
    }
    const versionSelect = page.getByRole('combobox', { name: 'Model deneyi sürümü' })
    const familySelect = page.getByRole('combobox', { name: 'Yayıncı senaryosu' })
    await familySelect.click()
    await page.getByRole('option', { name: 'T2 · Yakın tutarlı tekrar faturalar', exact: true }).click()
    await page.getByText('1–20 / 62', { exact: true }).waitFor()
    const outcomeSelect = page.getByRole('combobox', { name: 'Model sonucu' })
    await outcomeSelect.click()
    await page.getByRole('option', { name: 'Doğru alarm · TP', exact: true }).click()
    const row = page.getByRole('row', { name: new RegExp(samples.tp.transaction_id) })
    await row.waitFor()
    await row.getByRole('button').click()
    const reference = page.getByRole('heading', { name: 'Daha önceki benzer fatura · kaynak ilişkisi', exact: true })
    await reference.waitFor()
    await reference.scrollIntoViewIfNeeded()
    if (args.includes('--screenshots')) await page.screenshot({ path: path.join(screenshotDir, 'pair-evidence-desktop.png') })
    await outcomeSelect.click()
    await page.getByRole('option', { name: 'Kaçırılan pozitif · FN', exact: true }).click()
    await page.getByText('1–20 / 20', { exact: true }).waitFor()
    await page.getByRole('row', { name: new RegExp(samples.fn.transaction_id) }).waitFor()
    assert.equal(await reference.count(), 0, 'changing the filter clears previous evidence')

    await page.setViewportSize({ width: 390, height: 844 })
    await page.locator('#yeni-sentetik-aglar').evaluate((element) => element.scrollIntoView({ block: 'start' }))
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const dimensions = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, body: document.body.scrollWidth }))
    assert.ok(dimensions.document <= dimensions.viewport + 2 && dimensions.body <= dimensions.viewport + 2, JSON.stringify(dimensions))
    if (args.includes('--screenshots')) await page.screenshot({ path: path.join(screenshotDir, 'replications-mobile-390.png') })

    await versionSelect.click()
    await page.getByRole('option', { name: 'V1 · Dondurulmuş temel deney', exact: true }).click()
    await page.getByText('Dondurulmuş test sonucu · history_catboost_d6', { exact: true }).waitFor()
    assert.equal(await replicationHeading.count(), 0)
    assert.equal(await familySelect.count(), 0)
    await versionSelect.click()
    await page.getByRole('option', { name: 'V2 · Fatura ilişkileri ve yeni sentetik ağlar', exact: true }).click()
    await replicationHeading.waitFor()

    const reportRoute = '**/api/invoice-benchmark/report?version=v2'
    await page.route(reportRoute, (route) => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled v2 report failure' }) }))
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByText(/controlled v2 report failure/).waitFor()
    assert.equal(await replicationHeading.count(), 0)
    await page.unroute(reportRoute)
    await page.route(reportRoute, (route) => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(original) }))
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByText(/Sunucu yanıtının sürümü seçilen deneyle uyuşmuyor/).waitFor()
    assert.equal(await replicationHeading.count(), 0)
    assert.equal(await page.getByText('Dondurulmuş test sonucu · history_catboost_d6', { exact: true }).count(), 0)
    await page.unroute(reportRoute)
    await page.reload({ waitUntil: 'domcontentloaded' })
    await replicationHeading.waitFor()
    assert.deepEqual(diagnostics.browserErrors, [])
    assert.deepEqual(diagnostics.nonGetRequests, [])
  } finally { await browser.close() }
  return { ok: true, script: 'smoke-invoice-pairs-v2', analysis_id: report.analysis_id, fresh_records: 500_000,
    causal_pair_evidence: true, t2_tp: 42, t2_fn: 20, version_isolation: true, wrong_version_hides_data: true, unlabelled_to_labelled_navigation: true,
    report_failure_hides_data: true, mobile_width: 390, ...diagnostics }
}
main().then((result) => process.stdout.write(JSON.stringify(result) + '\n')).catch((error) => {
  process.stderr.write(JSON.stringify({ ok: false, error: error.stack ?? String(error), diagnostics }) + '\n')
  process.exitCode = 1
})
