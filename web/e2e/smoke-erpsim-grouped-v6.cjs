// Read-only real-bundle smoke; screenshots are the only files written.
const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const { chromium } = require('playwright-core')

const args = process.argv.slice(2)
const base = (args.find((arg) => !arg.startsWith('--')) ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const outcomes = ['tp', 'fp', 'fn', 'tn']
const candidates = ['source_cb_sqrt', 'relation_cb_sqrt', 'relation_cb_balanced', 'relation_lgb_balanced']
const modes = ['selected', ...candidates]
const benign = new Set(['NonFraud', 'Mass_Discount', 'Individual_Discount', 'Scrap'])
const labels = { tp: 'TP · doğru alarm', fp: 'FP · yanlış alarm', fn: 'FN · kaçırılan pozitif', tn: 'TN · doğru negatif' }
const diagnostics = { api_gets: 0, browser_errors: [], non_get_requests: [], failed_requests: [] }
const close = (left, right, tolerance = 1e-12) => assert.ok(Math.abs(left - right) <= tolerance, `${left} != ${right}`)
const route = (kind, params) => `/api/erpsim-grouped/${kind}?${new URLSearchParams(params)}`

async function json(url) {
  diagnostics.api_gets += 1
  const response = await fetch(base + url, { method: 'GET', redirect: 'error', signal: AbortSignal.timeout(180_000) })
  assert.ok(response.ok, `${url}: ${response.status} ${response.ok ? '' : await response.text()}`)
  return response.json()
}

function checkMetric(metric, documents, positives) {
  for (const key of ['tp', 'fp', 'fn', 'tn']) assert.ok(Number.isInteger(metric[key]) && metric[key] >= 0)
  assert.equal(metric.tp + metric.fp + metric.fn + metric.tn, documents)
  assert.equal(metric.tp + metric.fn, positives)
  assert.equal(metric.records, documents)
  if (metric.tp + metric.fp) close(metric.precision, metric.tp / (metric.tp + metric.fp))
  else assert.equal(metric.precision, null)
  close(metric.recall, metric.tp / positives)
}

function checkEvidence(evidence, item, report) {
  assert.equal(evidence.analysis_id, report.analysis_id)
  assert.equal(evidence.document_id, item.document_id)
  assert.equal(evidence.selected_model, item.model)
  assert.equal(evidence.fold, item.fold)
  assert.equal(evidence.flag, evidence.score >= evidence.threshold)
  assert.equal(evidence.is_fraud, item.is_fraud)
  close(evidence.score, item.score)
  close(evidence.threshold, item.threshold)
  assert.ok(evidence.source_rows.length > 0)
  assert.equal(evidence.source_rows_total, item.source_rows)
  if (evidence.source_rows_total <= 100) {
    assert.equal(evidence.source_rows.length, evidence.source_rows_total)
    assert.equal(evidence.is_fraud, evidence.source_rows.some((row) => !benign.has(row.Label)))
  }
  for (const name of candidates) {
    const metric = evidence.model_scores[name]
    assert.equal(metric.flag, metric.score >= metric.threshold)
    close(metric.threshold, report.nested.folds[item.fold].thresholds[name])
  }
  assert.ok(Object.keys(evidence.feature_values).length >= 412)
  const contribution = evidence.model_attribution
  assert.equal(contribution.method, 'native_tree_shap')
  assert.equal(contribution.unit, 'raw_log_odds')
  assert.ok(contribution.contributions.length <= 12 && contribution.contributions.length > 0)
  close(contribution.base_value + contribution.other_contribution + contribution.contributions.reduce((sum, value) => sum + value.contribution, 0), contribution.raw_margin, 1e-5)
  close(1 / (1 + Math.exp(-contribution.raw_margin)), evidence.score, 1e-6)
  close(contribution.score, evidence.score, 1e-6)
}

async function main() {
  const report = await json('/api/erpsim-grouped/report')
  assert.equal(report.version, 'erpsim_grouped_nested_v6')
  assert.deepEqual(report.candidates, candidates)
  assert.equal(report.completed_fits, 40)
  assert.equal(report.grouping.groups_spanning_folds, 0)
  assert.equal(report.development.documents, 32558)
  assert.equal(report.development.positive_documents, 18)
  checkMetric(report.nested.metrics, 32558, 18)
  const pages = {}
  const examples = {}
  const evidenceByMode = {}
  for (const mode of modes) {
    const metric = mode === 'selected' ? report.nested.metrics : report.candidate_nested_metrics[mode]
    checkMetric(metric, 32558, 18)
    pages[mode] = {}
    for (const outcome of outcomes) {
      const result = await json(route('examples', { model: mode, outcome, page: '1', page_size: '10' }))
      assert.equal(result.analysis_id, report.analysis_id)
      assert.equal(result.total, metric[outcome])
      for (const item of result.items) {
        assert.equal(item.flag, item.score >= item.threshold)
        assert.equal(item.is_fraud, outcome === 'tp' || outcome === 'fn')
        assert.equal(item.flag, outcome === 'tp' || outcome === 'fp')
        const expectedModel = mode === 'selected' ? report.nested.folds[item.fold].selected_model : mode
        assert.equal(item.model, expectedModel)
        close(item.threshold, report.nested.folds[item.fold].thresholds[expectedModel])
      }
      pages[mode][outcome] = result
    }
    const outcome = ['tp', 'fn', 'fp', 'tn'].find((value) => pages[mode][value].items.length)
    const item = pages[mode][outcome].items[0]
    const evidence = await json(route(`evidence/${encodeURIComponent(item.document_id)}`, { model: mode }))
    checkEvidence(evidence, item, report)
    examples[mode] = { outcome, item }
    evidenceByMode[mode] = evidence
  }
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  page.setDefaultTimeout(90_000)
  let inducedFailure = false
  page.on('pageerror', (error) => diagnostics.browser_errors.push(error.message))
  page.on('request', (request) => {
    if (request.url().startsWith(base) && request.method() !== 'GET') diagnostics.non_get_requests.push(request.method() + ' ' + request.url())
  })
  page.on('requestfailed', (request) => {
    if (!request.failure()?.errorText.includes('ERR_ABORTED')) diagnostics.failed_requests.push(request.url())
  })
  page.on('console', (message) => {
    if (message.type() === 'error' && !inducedFailure) diagnostics.browser_errors.push(message.text())
  })
  const screenshots = []
  try {
    await page.goto(base + '/grup-dogrulama', { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Benzer belgeleri ayırarak ölçün.' }).waitFor()
    await page.getByRole('heading', { name: 'Model ve eşik bu belgelerle seçilmedi.' }).waitFor()
    for (const mode of ['selected', 'relation_cb_sqrt']) {
      await page.getByRole('combobox', { name: 'İncelenen karar' }).selectOption(mode)
      assert.equal(await page.getByText('BELGE KANITI', { exact: true }).count(), 0)
      const { outcome, item } = examples[mode]
      await page.getByRole('button', { name: new RegExp('^' + labels[outcome]) }).click()
      const table = page.locator('section[aria-labelledby="examples-heading"] table')
      await table.locator('tbody tr').first().filter({ hasText: item.document_id }).waitFor()
      await table.locator('tbody tr').first().getByRole('button', { name: 'Aç', exact: true }).click()
      const heading = page.getByText('BELGE KANITI', { exact: true })
      await heading.waitFor()
      const panel = heading.locator('xpath=ancestor::section[1]')
      await panel.getByRole('heading', { name: item.document_id, exact: true }).waitFor()
      await panel.locator('summary').filter({ hasText: /^Model katkıları/ }).click()
      await panel.locator('summary').filter({ hasText: /^Model ayrıntıları/ }).click()
      await panel.getByText('Toplanan katkılar', { exact: true }).waitFor()
    }
    await page.evaluate(() => scrollTo(0, 0))
    if (args.includes('--screenshots')) {
      const directory = path.resolve(__dirname, '..', '..', 'outputs')
      await fs.mkdir(directory, { recursive: true })
      const destination = path.join(directory, 'grouped-v6-desktop.png')
      await page.screenshot({ path: destination, fullPage: true })
      screenshots.push(destination)
    }
    await page.setViewportSize({ width: 390, height: 844 })
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const width = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, body: document.body.scrollWidth }))
    assert.ok(width.document <= width.viewport + 2 && width.body <= width.viewport + 2, JSON.stringify(width))
    if (args.includes('--screenshots')) {
      const destination = path.resolve(__dirname, '..', '..', 'outputs', 'grouped-v6-mobile.png')
      await page.screenshot({ path: destination, fullPage: true })
      screenshots.push(destination)
    }
    inducedFailure = true
    await page.route('**/api/erpsim-grouped/report', (request) => request.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled smoke failure' }) }))
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByText(/controlled smoke failure/).first().waitFor()
    assert.equal(await page.getByRole('heading', { name: 'Model ve eşik bu belgelerle seçilmedi.' }).count(), 0)
    assert.equal(await page.getByText('BELGE KANITI', { exact: true }).count(), 0)
    await page.unroute('**/api/erpsim-grouped/report')
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Model ve eşik bu belgelerle seçilmedi.' }).waitFor()
    assert.deepEqual(diagnostics.non_get_requests, [])
    assert.deepEqual(diagnostics.browser_errors, [])
    assert.deepEqual(diagnostics.failed_requests, [])
  } finally {
    await browser.close()
  }
  return { ok: true, modes_checked: modes.length, outcome_pages: 20, evidence_checks: 5, mobile_width: 390, fail_closed: true, screenshots, ...diagnostics }
}
main().then((result) => process.stdout.write(JSON.stringify(result) + '\n')).catch((error) => {
  process.stdout.write(JSON.stringify({ ok: false, error: error.stack ?? String(error), diagnostics }) + '\n')
  process.exitCode = 1
})
