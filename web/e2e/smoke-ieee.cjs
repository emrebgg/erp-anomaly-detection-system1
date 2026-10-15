// GET-only real-bundle checks: three frozen policies, seven fixed candidates.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')

const args = process.argv.slice(2)
const base = (args.find((arg) => !arg.startsWith('--')) ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const version = args.find((arg) => arg.startsWith('--version='))?.slice('--version='.length) ?? 'v1'
assert.ok(['v1', 'v2'].includes(version), '--version must be v1 or v2')
const screenshots = []
const captureScreenshots = args.includes('--screenshots')
const screenshotDir = path.resolve(__dirname, '../../outputs/playwright', `ieee-${version}`)
const fitted = ['catboost_baseline_gpu', 'catboost_sqrt_gpu', 'catboost_balanced_gpu', 'lightgbm_weight10', 'lightgbm_balanced']
const candidates = [...fitted, 'mean_all', 'max_all']
const modes = ['balanced80', 'precision90', 'recall90']
const labels = { balanced80: 'Dengeli · ana politika', precision90: 'Yüksek precision', recall90: 'Yüksek recall' }
const outcomes = ['tp', 'fp', 'fn', 'tn']
const diagnostics = { api_gets: 0, browser_errors: [], non_get_requests: [], failed_requests: [] }
const near = (actual, expected, tolerance = 1e-8) => {
  assert.ok(Number.isFinite(actual) && Number.isFinite(expected), `non-finite comparison: ${actual}, ${expected}`)
  assert.ok(Math.abs(actual - expected) <= tolerance, `${actual} != ${expected}`)
}

async function json(path) {
  diagnostics.api_gets += 1
  const url = new URL(path, base + '/')
  url.searchParams.set('version', version)
  const response = await fetch(url, { method: 'GET', redirect: 'error', signal: AbortSignal.timeout(180_000) })
  assert.ok(response.ok, `${path}: HTTP ${response.status}: ${response.ok ? '' : await response.text()}`)
  return response.json()
}

function scopeCheck(payload) {
  if (version !== 'v2') return
  assert.equal(payload.prior_test_seen, true, 'V2 discloses that the period was already seen')
  assert.equal(payload.independent_test, false, 'V2 must not claim an independent blind test')
  assert.match(payload.scope_note, /daha önce görüldü/)
  assert.match(payload.scope_note, /bağımsız kör test değildir/)
}

function metricCheck(metric, records, positives, label) {
  for (const name of outcomes) assert.ok(Number.isInteger(metric[name]) && metric[name] >= 0, `${label}.${name}`)
  assert.equal(metric.records, records)
  assert.equal(metric.positive_records, positives)
  assert.equal(outcomes.reduce((sum, name) => sum + metric[name], 0), records)
  assert.equal(metric.tp + metric.fn, positives)
  assert.equal(metric.fp + metric.tn, records - positives, 'every test negative remains in denominator')
  if (metric.tp + metric.fp) near(metric.precision, metric.tp / (metric.tp + metric.fp), 1e-12)
  else assert.equal(metric.precision, null)
  near(metric.recall, metric.tp / positives, 1e-12)
  near(metric.f2, 5 * metric.tp / (5 * metric.tp + 4 * metric.fn + metric.fp), 1e-12)
  near(metric.false_alarms_per_10000_negatives, 10_000 * metric.fp / (records - positives), 1e-10)
  assert.equal(metric.both_90_targets_met, metric.tp >= 10 && metric.precision >= .9 && metric.recall >= .9)
}

function policyFor(report, mode, model) {
  return model === 'selected' ? report.selections[mode] : report.candidate_validation_selections[model][mode]
}

function itemCheck(item, outcome, threshold) {
  assert.ok(Number.isInteger(item.row_id) && item.row_id >= 0)
  assert.ok(Number.isFinite(item.TransactionDT) && item.TransactionDT >= 0)
  assert.ok(Number.isFinite(item.score) && item.score >= 0 && item.score <= 1)
  assert.equal(item.outcome, outcome)
  assert.equal(item.truth, outcome === 'tp' || outcome === 'fn')
  assert.equal(item.flag, outcome === 'tp' || outcome === 'fp')
  assert.equal(item.flag, item.score >= threshold)
  near(item.threshold, threshold, 1e-12)
}

function attributionCheck(component, featureValues) {
  assert.ok(fitted.includes(component.model))
  const attribution = component.attribution
  assert.equal(attribution.method, 'native_tree_shap')
  assert.equal(attribution.unit, 'raw_log_odds')
  assert.ok(attribution.contributions.length > 0 && attribution.contributions.length <= 12)
  const sum = attribution.base_value + attribution.other_contribution
    + attribution.contributions.reduce((total, entry) => total + entry.contribution, 0)
  near(sum, attribution.raw_margin, 1e-5)
  assert.ok(Math.abs(attribution.additivity_error) <= 1e-5)
  near(1 / (1 + Math.exp(-attribution.raw_margin)), component.score, 1e-6)
  near(attribution.score, component.score, 1e-6)
  for (const item of attribution.contributions) {
    assert.ok(Object.hasOwn(featureValues, item.feature), `unknown attribution input: ${item.feature}`)
    if (typeof item.value === 'number') near(item.value, featureValues[item.feature], 1e-12)
    else assert.deepEqual(item.value, featureValues[item.feature])
  }
}

function evidenceCheck(evidence, item, report, mode, model) {
  scopeCheck(evidence)
  const policy = policyFor(report, mode, model)
  assert.equal(evidence.analysis_id, report.analysis_id)
  assert.equal(evidence.row_id, item.row_id)
  assert.equal(evidence.mode, mode)
  assert.equal(evidence.model, policy.model)
  assert.equal(evidence.truth, item.truth)
  assert.equal(evidence.outcome, item.outcome)
  near(evidence.score, item.score, 1e-12)
  near(evidence.threshold, policy.threshold, 1e-12)
  assert.equal(evidence.flag, evidence.score >= evidence.threshold)
  assert.deepEqual(Object.keys(evidence.feature_values), report.feature_schema.columns)
  for (const forbidden of ['isFraud', 'TransactionDT', 'TransactionID']) {
    assert.ok(!Object.hasOwn(evidence.feature_values, forbidden), `forbidden model input: ${forbidden}`)
  }
  const expectedComponents = fitted.includes(policy.model) ? [policy.model] : fitted
  assert.deepEqual(evidence.model_attributions.map((entry) => entry.model), expectedComponents)
  for (const component of evidence.model_attributions) attributionCheck(component, evidence.feature_values)
  const scores = evidence.model_attributions.map((entry) => entry.score)
  const reconstructed = policy.model === 'mean_all' ? scores.reduce((total, entry) => total + entry, 0) / scores.length : Math.max(...scores)
  near(evidence.score, reconstructed, 1e-12)
  assert.equal(evidence.ensemble_rule, policy.model === 'mean_all' ? 'fixed_equal_mean' : policy.model === 'max_all' ? 'fixed_maximum' : null)
}

async function apiCheck() {
  const report = await json('/api/ieee/report')
  assert.equal(report.version, version === 'v1' ? 'ieee_real_recall_v1' : 'ieee_context_recall_v2')
  assert.equal(report.evaluation_kind, version === 'v1' ? 'independent_real_ieee_forward_time_holdout' : 'reused_ieee_forward_time_development_v2')
  scopeCheck(report)
  if (version === 'v2') {
    assert.equal(report.protocol.prior_test_seen, true)
    assert.equal(report.protocol.independent_test, false)
  }
  assert.equal(report.primary_policy, 'balanced80')
  assert.equal(report.system2_used, false)
  assert.equal(report.erp_performance, null)
  assert.equal(report.legal_compliance, null)
  assert.match(report.analysis_id, /^[0-9a-f]{64}$/)
  assert.deepEqual(report.candidates, candidates)
  assert.ok(report.split_summary.rows.test > 0)
  assert.ok(report.split_summary.positives.test >= 10)

  const selected = {}
  const pages = {}
  async function inspect(mode, model) {
    const policy = policyFor(report, mode, model)
    const metric = model === 'selected' ? report.test_metrics[mode] : report.candidate_test_metrics[model][mode]
    metricCheck(metric, report.split_summary.rows.test, report.split_summary.positives.test, `${mode}/${model}`)
    const results = {}
    for (const outcome of outcomes) {
      const params = new URLSearchParams({ mode, model, outcome, page: '1', page_size: '10' })
      const result = results[outcome] = await json(`/api/ieee/examples?${params}`)
      scopeCheck(result)
      assert.equal(result.analysis_id, report.analysis_id)
      assert.equal(result.mode, mode)
      assert.equal(result.model, policy.model)
      assert.equal(result.outcome, outcome)
      near(result.threshold, policy.threshold, 1e-12)
      assert.equal(result.total, metric[outcome], `${mode}/${model}/${outcome}: full population`)
      assert.equal(result.items.length, Math.min(10, metric[outcome]))
      assert.equal(result.page, 1)
      assert.equal(result.page_size, 10)
      for (const item of result.items) itemCheck(item, outcome, policy.threshold)
    }
    assert.equal(outcomes.reduce((total, outcome) => total + results[outcome].total, 0), metric.records)
    pages[`${mode}/${model}`] = results
    return results
  }

  for (const mode of modes) {
    const results = await inspect(mode, 'selected')
    const outcome = ['fn', 'tp', 'fp', 'tn'].find((name) => results[name].items.length)
    selected[mode] = { outcome, item: results[outcome].items[0] }
  }
  let evidenceCount = 0
  let componentCount = 0
  for (const model of candidates) {
    const results = await inspect('balanced80', model)
    const outcome = ['fn', 'tp', 'fp', 'tn'].find((name) => results[name].items.length)
    const item = results[outcome].items[0]
    const evidence = await json(`/api/ieee/evidence/${item.row_id}?${new URLSearchParams({ mode: 'balanced80', model })}`)
    evidenceCheck(evidence, item, report, 'balanced80', model)
    evidenceCount += 1
    componentCount += evidence.model_attributions.length
  }
  return { report, selected, pages, evidenceCount, componentCount }
}

function uiResponse(page, path, params = {}) {
  return page.waitForResponse((response) => {
    const url = new URL(response.url())
    return response.request().method() === 'GET' && url.pathname === path
      && url.searchParams.get('version') === version
      && Object.entries(params).every(([name, value]) => url.searchParams.get(name) === value)
  }, { timeout: 180_000 })
}

async function main() {
  const { report, selected, evidenceCount, componentCount } = await apiCheck()
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  let inducedFailure = false
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
  await context.route('**/*', (route) => {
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
      uiResponse(page, '/api/ieee/report'),
      uiResponse(page, '/api/ieee/examples', { mode: 'balanced80', model: 'selected', outcome: 'fn' }),
      page.goto(`${base}/ieee-cis?version=${version}`, { waitUntil: 'domcontentloaded' }),
    ])
    await page.getByRole('heading', { name: 'Yakalama oranını yanlış alarmla birlikte ölçün.' }).waitFor()
    await page.getByRole('heading', { name: `Üç sabit politika · ${version === 'v1' ? 'ilk kapalı zaman testi' : 'görülen dönemde geliştirme'}`, exact: true }).waitFor()
    assert.equal(new URL(page.url()).searchParams.get('version'), version)
    if (version === 'v2') {
      await page.getByText('GÖRÜLMÜŞ DÖNEM · geliştirme karşılaştırması. Yeni veri üzerinde genelleme başarısı olarak sunulmaz.', { exact: true }).waitFor()
    }
    await page.getByText(`Analiz kimliği: ${report.analysis_id}`, { exact: true }).waitFor()
    let currentOutcome = 'fn'
    for (let index = 0; index < modes.length; index += 1) {
      const mode = modes[index]
      if (index > 0) {
        await Promise.all([
          uiResponse(page, '/api/ieee/examples', { mode, model: 'selected', outcome: currentOutcome }),
          page.getByRole('button', { name: `${labels[mode]} incele`, exact: true }).click(),
        ])
        await page.getByTestId('ieee-evidence').waitFor({ state: 'detached' })
      }
      const sample = selected[mode]
      if (sample.outcome !== currentOutcome) {
        await Promise.all([
          uiResponse(page, '/api/ieee/examples', { mode, model: 'selected', outcome: sample.outcome }),
          page.getByRole('button', { name: new RegExp(`^${sample.outcome.toUpperCase()} ·`) }).click(),
        ])
        currentOutcome = sample.outcome
      }
      const table = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Gerçek test işlemini inceleyin' }) }).locator('table').first()
      // The first cell contains the exact source ID plus the label in a child paragraph.
      const matchedRow = table.locator('tbody tr').filter({ has: page.locator('td:first-child').filter({ hasText: new RegExp(`^${sample.item.row_id}\\s*Etiket`) }) })
      await matchedRow.waitFor()
      assert.equal(await matchedRow.count(), 1, `unique source row ${sample.item.row_id}`)
      const evidenceResponse = uiResponse(page, `/api/ieee/evidence/${sample.item.row_id}`, { mode, model: 'selected' })
      await matchedRow.getByRole('button', { name: 'Aç', exact: true }).click()
      const response = await evidenceResponse
      assert.ok(response.ok(), 'UI evidence response is successful')
      evidenceCheck(await response.json(), sample.item, report, mode, 'selected')
      await page.getByTestId('ieee-evidence').getByRole('heading', { name: `İşlem kanıtı · ${sample.item.row_id}`, exact: true }).waitFor()
    }

    if (captureScreenshots) {
      fs.mkdirSync(screenshotDir, { recursive: true })
      const destination = path.join(screenshotDir, 'desktop.png')
      await page.screenshot({ path: destination, fullPage: true })
      screenshots.push(destination)
    }

    const nextModel = candidates.find((name) => name !== report.selections.recall90.model)
    await Promise.all([
      uiResponse(page, '/api/ieee/examples', { mode: 'recall90', model: nextModel, outcome: currentOutcome }),
      page.getByRole('combobox', { name: 'İncelenen aday' }).selectOption(nextModel),
    ])
    await page.getByTestId('ieee-evidence').waitFor({ state: 'detached' })
    assert.equal(await page.getByRole('combobox', { name: 'İncelenen aday' }).inputValue(), nextModel)

    await page.setViewportSize({ width: 390, height: 844 })
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const width = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, body: document.body.scrollWidth }))
    assert.ok(width.document <= width.viewport + 2 && width.body <= width.viewport + 2, `390px overflow: ${JSON.stringify(width)}`)
    if (captureScreenshots) {
      const destination = path.join(screenshotDir, 'mobile.png')
      await page.screenshot({ path: destination, fullPage: true })
      screenshots.push(destination)
    }

    inducedFailure = true
    await page.route('**/api/ieee/report*', (route) => route.fulfill({
      status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled IEEE smoke failure' }),
    }))
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByText(/controlled IEEE smoke failure/).first().waitFor()
    assert.equal(await page.getByTestId('ieee-cis').count(), 0, 'failed integrity/report hides prior metrics')
    assert.equal(await page.getByTestId('ieee-evidence').count(), 0)
    assert.equal(await page.getByText('Gerçek test işlemini inceleyin', { exact: true }).count(), 0)
    await page.unroute('**/api/ieee/report*')
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByTestId('ieee-cis').waitFor()
    assert.deepEqual(diagnostics.non_get_requests, [])
    assert.deepEqual(diagnostics.browser_errors, [])
    assert.deepEqual(diagnostics.failed_requests, [])
  } finally {
    await browser.close()
  }
  return { ok: true, script: 'smoke-ieee', version, analysis_id: report.analysis_id,
    policy_modes_checked: modes.length, outcome_pages_checked: modes.length * outcomes.length + candidates.length * outcomes.length,
    evidence_checks: evidenceCount + modes.length, native_component_shap_checks: componentCount,
    mobile_width: 390, policy_change_clears_evidence: true, candidate_change_clears_evidence: true,
    report_failure_hides_old_metrics: true, api_gets: diagnostics.api_gets, non_get_requests: 0, browser_errors: 0,
    screenshots }
}

main().then((result) => process.stdout.write(JSON.stringify(result) + '\n')).catch((error) => {
  process.stdout.write(JSON.stringify({ ok: false, script: 'smoke-ieee', version, error: error.stack ?? String(error), diagnostics }) + '\n')
  process.exitCode = 1
})
