// Read-only real-bundle smoke for the frozen card-payment benchmark.
const assert = require('node:assert/strict')
const { chromium } = require('playwright-core')

const args = process.argv.slice(2)
const base = (args.find((arg) => !arg.startsWith('--')) ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const candidates = [
  'doc_source_cb_nan_sqrt',
  'doc_source_cb_nan_balanced',
  'doc_source_cb_nan_none',
  'doc_source_lgb_native_balanced',
  'doc_source_xgb_onehot_none',
]
const modes = ['selected', ...candidates]
const outcomes = ['tp', 'fp', 'fn', 'tn']
const diagnostics = { api_gets: 0, browser_errors: [], non_get_requests: [], failed_requests: [] }
const close = (actual, expected, tolerance = 1e-8) =>
  assert.ok(Math.abs(actual - expected) <= tolerance, `${actual} != ${expected}`)

async function json(route) {
  diagnostics.api_gets += 1
  const response = await fetch(base + route, {
    method: 'GET', redirect: 'error', signal: AbortSignal.timeout(180_000),
  })
  assert.ok(response.ok, `${route}: HTTP ${response.status} ${response.ok ? '' : await response.text()}`)
  return response.json()
}

const examplesRoute = (params) => `/api/card-payments/examples?${new URLSearchParams(params)}`

function checkMetric(metric, records, positives, label) {
  for (const key of ['tp', 'fp', 'fn', 'tn']) assert.ok(Number.isInteger(metric[key]) && metric[key] >= 0, `${label}.${key}`)
  assert.equal(metric.records, records, `${label}.records`)
  assert.equal(metric.positive_records, positives, `${label}.positive_records`)
  assert.equal(metric.tp + metric.fp + metric.fn + metric.tn, records, `${label}: outcome sum`)
  assert.equal(metric.tp + metric.fn, positives, `${label}: positive denominator`)
  assert.equal(metric.fp + metric.tn, records - positives, `${label}: negative denominator`)
  if (metric.tp + metric.fp) close(metric.precision, metric.tp / (metric.tp + metric.fp), 1e-12)
  else assert.equal(metric.precision, null)
  if (positives) close(metric.recall, metric.tp / positives, 1e-12)
  else assert.equal(metric.recall, null)
}

function checkOutcomeItem(item, outcome, model, report) {
  assert.equal(item.outcome, outcome)
  assert.equal(item.model, model === 'selected' ? report.selected_model : model)
  assert.equal(item.flag, item.score >= report.thresholds[item.model])
  assert.equal(item.truth, outcome === 'tp' || outcome === 'fn')
  assert.equal(item.flag, outcome === 'tp' || outcome === 'fp')
  assert.ok(Number.isInteger(item.row_id) && item.row_id >= 0)
  assert.ok(Number.isFinite(item.score) && item.score >= 0 && item.score <= 1)
}

function checkEvidence(evidence, item, mode, report) {
  const expectedModel = mode === 'selected' ? report.selected_model : mode
  assert.equal(evidence.analysis_id, report.analysis_id)
  assert.equal(evidence.row_id, item.row_id)
  assert.equal(evidence.model, expectedModel)
  assert.equal(evidence.selected_model, expectedModel)
  assert.equal(evidence.flag, evidence.score >= evidence.threshold)
  assert.equal(evidence.truth, item.truth)
  assert.equal(evidence.outcome, item.outcome)
  close(evidence.score, item.score)
  close(evidence.threshold, report.thresholds[expectedModel])
  assert.equal(Object.keys(evidence.feature_values).length, 29)
  assert.ok(!Object.hasOwn(evidence.feature_values, 'Time'))
  assert.ok(!Object.hasOwn(evidence.feature_values, 'Class'))
  assert.ok(Object.keys(evidence.feature_values).includes('Amount'))

  const attribution = evidence.model_attribution
  assert.equal(attribution.method, 'native_tree_shap')
  assert.equal(attribution.unit, 'raw_log_odds')
  assert.ok(attribution.contributions.length > 0 && attribution.contributions.length <= 12)
  const shownSum = attribution.base_value + attribution.other_contribution
    + attribution.contributions.reduce((sum, entry) => sum + entry.contribution, 0)
  close(shownSum, attribution.raw_margin, 1e-5)
  assert.ok(Math.abs(attribution.additivity_error) <= 1e-5)
  close(1 / (1 + Math.exp(-attribution.raw_margin)), evidence.score, 1e-6)
  close(attribution.score, evidence.score, 1e-6)
  for (const contribution of attribution.contributions) {
    assert.ok(Object.hasOwn(evidence.feature_values, contribution.feature))
    close(contribution.value, evidence.feature_values[contribution.feature], 1e-12)
  }
}

async function inspectApi() {
  const report = await json('/api/card-payments/report')
  assert.equal(report.version, 'real_card_payments_temporal_v1')
  assert.match(report.analysis_id, /^[0-9a-f]{64}$/)
  assert.deepEqual(report.candidates, candidates)
  assert.ok(candidates.includes(report.selected_model))
  assert.deepEqual(report.split_summary.row_counts, { train: 144786, validation: 46285, test: 92576, purged: 1160 })
  assert.deepEqual(report.split_summary.positive_counts, { train: 281, validation: 96, test: 115, purged: 0 })

  const pages = {}
  const evidenceByMode = {}
  for (const mode of modes) {
    const chosen = mode === 'selected' ? report.selected_model : mode
    const metric = report.test_metrics[chosen]
    checkMetric(metric, 92_576, 115, `${mode}.test_metrics`)
    pages[mode] = {}
    for (const outcome of outcomes) {
      const params = { model: mode, outcome, page: '1', page_size: '10' }
      const page = pages[mode][outcome] = await json(examplesRoute(params))
      assert.equal(page.analysis_id, report.analysis_id)
      assert.equal(page.model, chosen)
      assert.equal(page.outcome, outcome)
      assert.equal(page.total, metric[outcome], `${mode}.${outcome}: full outcome count`)
      assert.equal(page.items.length, Math.min(10, metric[outcome]), `${mode}.${outcome}: page size`)
      for (const item of page.items) checkOutcomeItem(item, outcome, mode, report)
    }
    assert.equal(outcomes.reduce((sum, outcome) => sum + pages[mode][outcome].total, 0), metric.records)

    const outcome = outcomes.find((key) => pages[mode][key].items.length > 0)
    assert.ok(outcome, `${mode} must expose at least one example`)
    const item = pages[mode][outcome].items[0]
    const evidence = await json(`/api/card-payments/evidence/${item.row_id}?${new URLSearchParams({ model: mode })}`)
    checkEvidence(evidence, item, mode, report)
    evidenceByMode[mode] = { outcome, item, evidence }
  }
  return { report, pages, evidenceByMode }
}

function uiResponse(page, path, params = {}) {
  return page.waitForResponse((response) => {
    const url = new URL(response.url())
    return response.request().method() === 'GET' && url.pathname === path
      && Object.entries(params).every(([key, value]) => url.searchParams.get(key) === value)
  }, { timeout: 90_000 })
}

async function main() {
  const { report, evidenceByMode } = await inspectApi()
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  let inducedFailure = false
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
  await context.route('**/*', async (route) => {
    if (route.request().method() !== 'GET') {
      diagnostics.non_get_requests.push(`${route.request().method()} ${route.request().url()}`)
      return route.abort('blockedbyclient')
    }
    return route.continue()
  })
  const page = await context.newPage()
  page.setDefaultTimeout(60_000)
  page.on('pageerror', (error) => diagnostics.browser_errors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error' && !inducedFailure) diagnostics.browser_errors.push(message.text())
  })
  page.on('requestfailed', (request) => {
    if (request.failure()?.errorText !== 'net::ERR_ABORTED') diagnostics.failed_requests.push(request.url())
  })
  page.on('response', (response) => {
    if (response.status() >= 400 && !inducedFailure) diagnostics.browser_errors.push(`HTTP ${response.status()} ${response.url()}`)
  })

  try {
    await Promise.all([
      uiResponse(page, '/api/card-payments/report'),
      uiResponse(page, '/api/card-payments/examples', { model: 'selected', outcome: 'fn', page: '1', page_size: '10' }),
      page.goto(`${base}/kart-odemeleri`, { waitUntil: 'domcontentloaded' }),
    ])
    await page.getByRole('heading', { name: 'Gerçek kart işlemlerinde sahteciliği ölçün.' }).waitFor()
    await page.getByText(`Analiz kimliği: ${report.analysis_id}`, { exact: true }).waitFor()
    assert.equal(await page.getByText(report.selected_model, { exact: true }).count(), 1)

    const mode = 'selected'
    const sample = evidenceByMode[mode]
    const outcomeButton = page.getByRole('button', { name: new RegExp(`^${sample.outcome.toUpperCase()} ·`) })
    if (sample.outcome !== 'fn') {
      await Promise.all([
        uiResponse(page, '/api/card-payments/examples', { model: 'selected', outcome: sample.outcome, page: '1', page_size: '10' }),
        outcomeButton.click(),
      ])
    }
    const exampleTable = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Test kararını inceleyin' }) }).locator('table').first()
    const row = exampleTable.locator('tbody tr').filter({ hasText: String(sample.item.row_id) })
    await row.getByRole('button', { name: 'Aç', exact: true }).click()
    const evidencePanel = page.getByTestId('payment-evidence')
    await evidencePanel.waitFor()
    await evidencePanel.getByRole('heading', { name: `İşlem kanıtı · ${sample.item.row_id}` }).waitFor()

    const nextMode = candidates.find((candidate) => candidate !== report.selected_model)
    await Promise.all([
      uiResponse(page, '/api/card-payments/examples', { model: nextMode, outcome: sample.outcome, page: '1', page_size: '10' }),
      page.getByRole('combobox', { name: 'İncelenen model' }).selectOption(nextMode),
    ])
    await page.getByTestId('payment-evidence').waitFor({ state: 'detached' })
    assert.equal(await page.getByText(`İşlem kanıtı · ${sample.item.row_id}`, { exact: false }).count(), 0,
      'changing model clears prior row evidence')
    assert.equal(await page.getByRole('combobox', { name: 'İncelenen model' }).inputValue(), nextMode)

    await page.setViewportSize({ width: 390, height: 844 })
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const width = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, body: document.body.scrollWidth }))
    assert.ok(width.document <= width.viewport + 2 && width.body <= width.viewport + 2, `390px overflow: ${JSON.stringify(width)}`)

    inducedFailure = true
    await page.route('**/api/card-payments/report', (route) => route.fulfill({
      status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled smoke failure' }),
    }))
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByText(/controlled smoke failure/).first().waitFor()
    assert.equal(await page.getByTestId('card-payments').count(), 0, 'failed report hides prior metrics and evidence')
    assert.equal(await page.getByText('Test kararını inceleyin', { exact: true }).count(), 0)
    await page.unroute('**/api/card-payments/report')
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Gerçek kart işlemlerinde sahteciliği ölçün.' }).waitFor()

    assert.deepEqual(diagnostics.non_get_requests, [])
    assert.deepEqual(diagnostics.browser_errors, [])
    assert.deepEqual(diagnostics.failed_requests, [])
  } finally {
    await browser.close()
  }
  return {
    ok: true,
    script: 'smoke-card-payments',
    selected_model: report.selected_model,
    modes_checked: modes.length,
    outcome_pages_checked: modes.length * outcomes.length,
    evidence_shap_checks: modes.length,
    mobile_width: 390,
    model_change_clears_evidence: true,
    report_failure_hides_old_metrics: true,
    non_get_requests: diagnostics.non_get_requests.length,
    browser_errors: diagnostics.browser_errors.length,
    api_gets: diagnostics.api_gets,
  }
}

main().then((result) => process.stdout.write(JSON.stringify(result) + '\n')).catch((error) => {
  process.stdout.write(JSON.stringify({ ok: false, script: 'smoke-card-payments', error: error.stack ?? String(error), diagnostics }) + '\n')
  process.exitCode = 1
})
