// Real API teacher-demo smoke. Only GET requests; optional screenshots are the only artifacts written.
const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const { chromium } = require('playwright-core')

const args = process.argv.slice(2)
const base = (args.find((arg) => !arg.startsWith('--')) ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const screenshotsEnabled = args.includes('--screenshots')
const outcomes = ['tp', 'fp', 'fn', 'tn']
const members = ['v2::doc_account_cb', 'v2::row_account_cb_max', 'v3::doc_source_cb', 'v3::row_source_account_cb_max', 'v2::doc_context_cb']
const families = {
  doc_pair: [members[0], members[2]], row_pair: [members[1], members[3]],
  cross: [members[1], members[2]], other_cross: [members[0], members[3]],
  four: members.slice(0, 4), context_source: [members[4], members[2]],
}
const expectedSpecs = Object.fromEntries(Object.entries(families).flatMap(([family, keys]) =>
  ['mean', 'max'].map((operation) => [`${family}_${operation}`, { operation, members: keys }])))
const candidates = Object.keys(expectedSpecs)
const evidenceCache = new Map()
const diagnostics = { apiGets: 0, componentChecks: 0, browserErrors: [], forbiddenRequests: [], failedRequests: [] }
const expectedSyntheticFailures = new Set()
let syntheticFailurePhase = false
const integer = (value) => value.toLocaleString('tr-TR')
const decimal = (value, digits = 4) => value.toLocaleString('tr-TR', { minimumFractionDigits: digits, maximumFractionDigits: digits })
const decimalOrDash = (value) => value === null || value === undefined ? '–' : decimal(value, 5)
const percent = (value) => value === null ? '–' : `%${(value * 100).toLocaleString('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}`
const show = (value) => value === null || value === undefined || value === '' ? '–'
  : typeof value === 'boolean' ? (value ? 'Evet' : 'Hayır') : typeof value === 'object' ? JSON.stringify(value) : String(value)
const normalized = (value) => value.replace(/\s+/g, ' ').trim()

function approximately(actual, expected, label, tolerance = 1e-12) {
  if (actual === null || expected === null) return assert.equal(actual, expected, label)
  assert.ok(Number.isFinite(actual) && Number.isFinite(expected) && Math.abs(actual - expected) <= tolerance,
    `${label}: ${actual} differs from ${expected}`)
}

function scoreFlag(score, threshold, flag, label) {
  assert.ok(Number.isFinite(score) && score >= 0 && score <= 1, `${label}: score outside [0,1]`)
  assert.ok(Number.isFinite(threshold) && threshold >= 0 && threshold <= 1, `${label}: invalid frozen threshold`)
  assert.equal(flag, score >= threshold, `${label}: flag differs from >= threshold`)
}

function checkMetric(metric, documents, positives, label) {
  for (const key of ['tp', 'fp', 'fn', 'tn', 'alarms', 'records']) {
    assert.ok(Number.isInteger(metric[key]) && metric[key] >= 0, `${label}.${key}: invalid count`)
  }
  assert.equal(metric.records, documents, `${label}: document count`)
  assert.equal(metric.tp + metric.fn, positives, `${label}: positive count`)
  assert.equal(metric.fp + metric.tn, documents - positives, `${label}: negative count`)
  assert.equal(metric.alarms, metric.tp + metric.fp, `${label}: alarm count`)
  approximately(metric.precision, metric.alarms ? metric.tp / metric.alarms : null, `${label}.precision`)
  approximately(metric.recall, positives ? metric.tp / positives : null, `${label}.recall`)
  const denominator = 2 * metric.tp + metric.fp + metric.fn
  approximately(metric.f1, denominator ? 2 * metric.tp / denominator : null, `${label}.f1`)
  assert.ok(metric.average_precision === null || Number.isFinite(metric.average_precision), `${label}.AP`)
}

async function json(route) {
  diagnostics.apiGets += 1
  const response = await fetch(base + route, { method: 'GET', redirect: 'error', signal: AbortSignal.timeout(180_000) })
  assert.ok(response.ok, `${route}: HTTP ${response.status} ${response.ok ? '' : await response.text()}`)
  return response.json()
}

function evidenceUrl(version, documentId, model) {
  return `/api/erpsim-context/evidence/${encodeURIComponent(documentId)}?${new URLSearchParams({ version, model })}`
}

function getEvidence(version, documentId, model) {
  const key = `${version}/${documentId}/${model}`
  if (!evidenceCache.has(key)) evidenceCache.set(key, json(evidenceUrl(version, documentId, model)))
  return evidenceCache.get(key)
}

async function checkEvidence(evidence, item, candidate, report, parents) {
  assert.equal(evidence.analysis_id, report.analysis_id)
  assert.equal(evidence.document_id, item.document_id)
  assert.equal(evidence.selected_model, candidate)
  assert.equal(evidence.experiment_selected_model, report.selected_model)
  approximately(evidence.score, item.score, `${candidate}: example/evidence score`)
  assert.equal(evidence.threshold, report.thresholds[candidate])
  assert.equal(evidence.flag, item.flag)
  assert.equal(evidence.is_fraud, item.is_fraud)
  assert.deepEqual(evidence.positive_scenarios, item.positive_scenarios)
  scoreFlag(evidence.score, evidence.threshold, evidence.flag, candidate)
  assert.equal(evidence.model_input_unit, 'ensemble')
  assert.equal(evidence.focus_record_id, null)
  const spec = expectedSpecs[candidate]
  assert.equal(evidence.pooling_rule, spec.operation)
  assert.deepEqual(Object.keys(evidence.model_scores).sort(), [...candidates].sort())
  for (const name of candidates) {
    const model = evidence.model_scores[name]
    assert.equal(model.threshold, report.thresholds[name])
    scoreFlag(model.score, model.threshold, model.flag, name)
  }
  assert.equal(evidence.source_rows_total, item.source_rows)
  assert.equal(evidence.source_rows.length, Math.min(evidence.source_rows_total, 100), 'source head coverage')
  assert.equal(new Set(evidence.source_rows.map((row) => row.record_id)).size, evidence.source_rows.length)
  for (const [index, row] of evidence.source_rows.entries()) {
    assert.equal(row.document_id, item.document_id, 'source row document alignment')
    assert.ok(row.record_id && Object.hasOwn(row, 'Label'), 'source identity/label fields')
    if (index) assert.ok(row.source_row >= evidence.source_rows[index - 1].source_row, 'source head must retain source order')
  }
  const components = evidence.component_evidence
  assert.deepEqual(components.map((component) => component.key), spec.members)
  const expectedScore = spec.operation === 'mean'
    ? components.reduce((sum, component) => sum + component.score, 0) / components.length
    : Math.max(...components.map((component) => component.score))
  approximately(evidence.score, expectedScore, `${candidate}: fixed ${spec.operation} formula`)
  const contributors = []
  for (const component of components) {
    const [version, model] = component.key.split('::')
    assert.equal(component.version, version)
    assert.equal(component.model, model)
    assert.equal(component.parent_analysis_id, parents[version].analysis_id)
    assert.equal(component.parent_threshold, parents[version].thresholds[model], 'component must use its own parent threshold')
    scoreFlag(component.score, component.parent_threshold, component.parent_flag, component.key)
    const active = spec.operation === 'mean' || Math.abs(component.score - expectedScore) <= 1e-12
    assert.equal(component.active_in_fusion, active, `${component.key}: active member`)
    const parent = await getEvidence(version, item.document_id, model)
    approximately(component.score, parent.score, `${component.key}: parent evidence score`)
    assert.equal(component.parent_flag, parent.flag)
    assert.equal(component.parent_threshold, parent.threshold)
    for (const field of ['model_input_unit', 'pooling_rule', 'focus_record_id', 'contributing_record_ids', 'feature_values']) {
      assert.deepEqual(component[field], parent[field], `${component.key}: own ${field}`)
    }
    assert.ok(Object.keys(component.feature_values).length, 'parent input evidence cannot be empty')
    if (active) contributors.push(...component.contributing_record_ids)
    diagnostics.componentChecks += 1
  }
  assert.deepEqual(evidence.contributing_record_ids, [...new Set(contributors)], 'only active component contributors')
}

async function inspectApi() {
  const report = await json('/api/erpsim-context/report?version=v4')
  const parents = { v2: await json('/api/erpsim-context/report?version=v2'), v3: await json('/api/erpsim-context/report?version=v3') }
  assert.equal(report.version, 'erpsim_fusion_v4')
  assert.match(report.analysis_id, /^[0-9a-f]{64}$/)
  assert.deepEqual(report.candidates, candidates)
  assert.deepEqual(report.fusion_specs, expectedSpecs)
  assert.ok(candidates.includes(report.selected_model))
  assert.equal(report.development.positive_documents, 18)
  assert.equal(report.new_classifier_fits, 0)
  assert.ok(report.scope_note && report.limitations.length && report.protocol.evaluation_status)
  for (const version of ['v2', 'v3']) assert.equal(report.parent_analyses[version].analysis_id, parents[version].analysis_id)
  const pages = {}
  for (const candidate of candidates) {
    pages[candidate] = {}
    for (const [label, metric, documents, positives] of [
      ['oof', report.oof_metrics[candidate], report.development.documents, report.development.positive_documents],
      ['fraud_3', report.test.model_metrics[candidate], report.test.documents, report.test.positive_documents],
      ['normal_1', report.normal_stress.model_metrics[candidate], report.normal_stress.documents, 0],
    ]) checkMetric(metric, documents, positives, `${candidate}.${label}`)
    for (const outcome of outcomes) {
      const route = `/api/erpsim-context/examples?${new URLSearchParams({ version: 'v4', model: candidate, outcome, page: '1', page_size: '5' })}`
      const page = pages[candidate][outcome] = await json(route)
      assert.equal(page.analysis_id, report.analysis_id)
      assert.equal(page.model, candidate)
      assert.equal(page.total, report.test.model_metrics[candidate][outcome])
      assert.equal(page.page, 1)
      assert.equal(page.page_size, 5)
      assert.equal(page.items.length, Math.min(5, page.total))
      assert.equal(new Set(page.items.map((item) => item.document_id)).size, page.items.length)
      for (const item of page.items) {
        assert.equal(item.is_fraud, outcome === 'tp' || outcome === 'fn')
        assert.equal(item.flag, outcome === 'tp' || outcome === 'fp')
        scoreFlag(item.score, report.thresholds[candidate], item.flag, `${candidate}.${outcome}`)
      }
    }
    assert.equal(outcomes.reduce((sum, outcome) => sum + pages[candidate][outcome].total, 0), report.test.documents)
    const sample = outcomes.map((outcome) => pages[candidate][outcome].items[0]).find(Boolean)
    assert.ok(sample, `${candidate}: evidence sample missing`)
    await checkEvidence(await getEvidence('v4', sample.document_id, candidate), sample, candidate, report, parents)
  }
  return { report, parents, pages }
}

function uiResponse(page, kind, version, extra = {}) {
  return page.waitForResponse((response) => {
    const url = new URL(response.url())
    return response.request().method() === 'GET' && url.pathname === `/api/erpsim-context/${kind}`
      && url.searchParams.get('version') === version && Object.entries(extra).every(([key, value]) => url.searchParams.get(key) === value)
  }, { timeout: 180_000 })
}

async function visibleText(locator, value) {
  await locator.getByText(value, { exact: true }).first().waitFor({ state: 'visible', timeout: 60_000 })
}

async function checkUiReport(page, report, version) {
  await visibleText(page.locator('section[aria-labelledby="scope-title"]'), report.scope_note)
  await visibleText(page.locator('section[aria-labelledby="scope-title"]'), `ERPsim ${version.toUpperCase()}`)
  await visibleText(page.locator('section[aria-labelledby="scope-title"]'), `Tamamlanmış muhasebe belgeleri; ${integer(report.test.documents)} stres belgesi.`)
  const section = page.locator('section[aria-labelledby="model-title"]')
  await visibleText(section, report.selected_model)
  const oof = report.oof_metrics[report.selected_model]
  const metric = report.test.model_metrics[report.selected_model]
  for (const [label, value] of [
    ['OOF precision', percent(oof.precision)],
    ['OOF recall', percent(oof.recall)],
    ['OOF AP', decimalOrDash(oof.average_precision)],
    ['Stres AP', decimalOrDash(metric.average_precision)],
  ]) await visibleText(section.getByText(label, { exact: true }).locator('..'), value)
  const stress = section.getByText('Stres precision / recall:', { exact: false })
  assert.equal(normalized(await stress.innerText()), `Stres precision / recall: ${percent(metric.precision)} / ${percent(metric.recall)} · ${integer(metric.tp)} TP · ${integer(metric.fp)} FP · ${integer(metric.fn)} FN · ${integer(metric.tn)} TN`)
  const status = (value) => value === true ? 'Karşılandı' : value === false ? 'Karşılanmadı' : 'Raporlanmadı'
  await visibleText(section.getByText('OOF %90 hedefi', { exact: true }).locator('..'), status(oof.both_90_targets_met))
  const promotion = section.getByText('Önceki modele göre geliştirme kapısı', { exact: true }).locator('..')
  await visibleText(promotion, status(report.promotion_eligible))
  if (report.prior_oof) {
    await visibleText(promotion, `OOF F1 / AP / TP: ${decimalOrDash(oof.f1)} / ${decimalOrDash(oof.average_precision)} / ${integer(oof.tp)} · önceki ${decimalOrDash(report.prior_oof.f1)} / ${decimalOrDash(report.prior_oof.average_precision)} / ${integer(report.prior_oof.tp)}`)
  }
  if (version === 'v4') {
    // These distinct results belong to the immutable v4 study; never equate its two gates.
    assert.equal(oof.both_90_targets_met, false, 'v4 %90 target is not met')
    assert.equal(report.promotion_eligible, true, 'v4 prior-model DEV promotion gate is met')
  }
  await visibleText(page.locator('footer'), `Analiz kimliği: ${report.analysis_id}`)
  assert.equal(await page.getByRole('button', { name: `ERPsim ${version.toUpperCase()}`, exact: true }).getAttribute('aria-pressed'), 'true')
}

async function checkUiEvidence(page, item, evidence) {
  await page.getByRole('heading', { name: item.document_id, exact: true }).waitFor({ timeout: 60_000 })
  const panel = page.getByRole('heading', { name: item.document_id, exact: true }).locator('xpath=ancestor::div[@aria-live="polite"][1]')
  await visibleText(panel, 'Model kararı')
  await visibleText(panel, 'Yayıncı simülasyon etiketi')
  await visibleText(panel, evidence.is_fraud ? 'Pozitif' : 'Negatif')
  await visibleText(panel, evidence.flag ? 'Alarm' : 'Alarm yok')
  await visibleText(panel, `Skor ${decimal(evidence.score)} · eşik ${decimal(evidence.threshold)}`)
  await panel.locator('summary').filter({ hasText: /^Model ayrıntıları/ }).click()
  const components = panel.locator('section[aria-labelledby="fusion-components-title"]')
  await components.getByRole('heading', { name: 'Birleşimi oluşturan model skorları', exact: true }).waitFor({ state: 'visible' })
  assert.equal(await components.locator('tbody tr').count(), evidence.component_evidence.length)
  for (const [index, component] of evidence.component_evidence.entries()) {
    const cells = components.locator('tbody tr').nth(index).locator('th,td')
    assert.equal(normalized(await cells.nth(0).innerText()), component.key)
    assert.equal(normalized(await cells.nth(1).innerText()), decimal(component.score))
    assert.equal(normalized(await cells.nth(2).innerText()), component.active_in_fusion
      ? (evidence.pooling_rule === 'mean' ? 'Katkı veriyor' : 'Maksimum bileşen') : 'Katkı vermiyor')
    assert.equal(normalized(await cells.nth(3).innerText()), decimal(component.parent_threshold))
    assert.equal(normalized(await cells.nth(4).innerText()), `${component.parent_flag ? 'Alarm' : 'Alarm yok'} (bileşen eşiğiyle)`)
  }
  return panel
}

async function expandSource(panel, evidence) {
  assert.ok(evidence.source_rows.length, 'source evidence required for UI expansion')
  const summary = panel.locator('summary').filter({ hasText: /^Satırların tüm alanlarını aç$/ })
  await summary.click()
  const first = summary.locator('..').locator('details').first()
  await first.locator('summary').click()
  const actual = await first.locator('dd').allTextContents()
  assert.deepEqual(actual.map(normalized), Object.values(evidence.source_rows[0]).map((value) => normalized(show(value))), 'expanded source fields must show actual API data')
  assert.equal(await first.locator('dt').count(), Object.keys(evidence.source_rows[0]).length)
}

async function checkFailureRegressions(page, report, pages) {
  const outcome = pages[report.selected_model].fp.items.length ? 'fp'
    : outcomes.find((name) => pages[report.selected_model][name].items.length)
  const item = pages[report.selected_model][outcome].items[0]
  const evidence = await getEvidence('v4', item.document_id, report.selected_model)
  const apiPattern = '**/api/erpsim-context/**'
  const examples = page.locator('section[aria-labelledby="examples-title"]')

  async function warm() {
    await Promise.all([uiResponse(page, 'report', 'v4'), uiResponse(page, 'examples', 'v4', { outcome: 'fp' }),
      page.goto(base + '/hoca-demo?version=v4', { waitUntil: 'domcontentloaded' })])
    await checkUiReport(page, report, 'v4')
    if (outcome !== 'fp') {
      await Promise.all([uiResponse(page, 'examples', 'v4', { outcome }),
        page.getByRole('group', { name: 'Belge sonuç türü' }).getByRole('button', { name: new RegExp(`^${outcome.toUpperCase()}`) }).click()])
    }
    await examples.locator('table').first().locator('tbody tr').first().getByRole('button', { name: 'Aç', exact: true }).waitFor()
    await Promise.all([uiResponse(page, `evidence/${encodeURIComponent(item.document_id)}`, 'v4', { model: 'selected' }),
      examples.locator('table').first().locator('tbody tr').first().getByRole('button', { name: 'Aç', exact: true }).click()])
    await checkUiEvidence(page, item, evidence)
  }

  async function failResponse(route, detail) {
    assert.equal(route.request().method(), 'GET', 'synthetic regression remains GET-only')
    expectedSyntheticFailures.add(route.request().url())
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail }) })
  }

  for (const kind of ['report', 'examples']) {
    await warm()
    const detail = `Synthetic ${kind} integrity failure; cached payload must be hidden`
    let release
    const stalled = new Promise((resolve) => { release = resolve })
    const pending = []
    const started = {}
    const seen = Object.fromEntries(['report', 'examples'].map((name) => [name, new Promise((resolve) => { started[name] = resolve })]))
    const handler = async (route) => {
      const url = new URL(route.request().url())
      const resource = url.pathname.split('/').at(-1)
      if (route.request().method() !== 'GET') return route.fallback()
      if (url.searchParams.get('version') === 'v3' && ['report', 'examples'].includes(resource)) {
        started[resource]()
        // Keep both v3 resources unsettled so useApi still retains its previous v4 data.
        const cleanup = stalled.then(() => route.abort('aborted').catch(() => {}))
        pending.push(cleanup)
        return cleanup
      }
      if (url.searchParams.get('version') === 'v4' && resource === kind) return failResponse(route, detail)
      return route.fallback()
    }
    syntheticFailurePhase = true
    await page.route(apiPattern, handler)
    try {
      await Promise.all([seen.report, seen.examples, page.getByRole('button', { name: 'ERPsim V3', exact: true }).click()])
      await Promise.all([uiResponse(page, kind, 'v4'), page.getByRole('button', { name: 'ERPsim V4', exact: true }).click()])
      await visibleText(page, detail)
      assert.equal(await page.getByText('BELGE KANITI', { exact: true }).count(), 0, `${kind} failure must hide selected evidence`)
      if (kind === 'report') {
        assert.equal(await page.locator('section[aria-labelledby="scope-title"]').count(), 0, 'failed report must hide cached scope')
        assert.equal(await page.locator('section[aria-labelledby="model-title"]').count(), 0, 'failed report must hide ADIM 02')
        assert.equal(await examples.count(), 0, 'failed report must hide cached examples')
      } else {
        await checkUiReport(page, report, 'v4')
        assert.equal(await examples.locator('tbody tr').count(), 0, 'failed examples must hide cached rows')
        assert.equal(await examples.getByRole('button', { name: 'Aç', exact: true }).count(), 0, 'failed examples must disable evidence selection')
      }
    } finally {
      release()
      await Promise.allSettled(pending)
      await page.unroute(apiPattern, handler)
      syntheticFailurePhase = false
    }
  }

  await warm()
  // Unmount the previously successful evidence, then fail its exact GET when reopened.
  await page.getByRole('group', { name: 'Belge sonuç türü' }).getByRole('button', { name: new RegExp(`^${outcome.toUpperCase()}`) }).click()
  await page.getByText('BELGE KANITI', { exact: true }).waitFor({ state: 'detached' })
  const detail = 'Synthetic evidence integrity failure; source payload must be hidden'
  const handler = async (route) => {
    const url = new URL(route.request().url())
    if (route.request().method() === 'GET' && url.searchParams.get('version') === 'v4'
      && url.pathname === `/api/erpsim-context/evidence/${encodeURIComponent(item.document_id)}`) return failResponse(route, detail)
    return route.fallback()
  }
  syntheticFailurePhase = true
  await page.route(apiPattern, handler)
  try {
    await Promise.all([uiResponse(page, `evidence/${encodeURIComponent(item.document_id)}`, 'v4', { model: 'selected' }),
      examples.locator('table').first().locator('tbody tr').first().getByRole('button', { name: 'Aç', exact: true }).click()])
    await visibleText(page, detail)
    assert.equal(await page.getByText('BELGE KANITI', { exact: true }).count(), 0, 'failed evidence must hide cached document body')
    assert.equal(await page.getByRole('heading', { name: 'Kaynak satırlar', exact: true }).count(), 0, 'failed evidence must hide source rows')
    assert.equal(await page.getByRole('heading', { name: 'Birleşimi oluşturan model skorları', exact: true }).count(), 0, 'failed evidence must hide components')
    assert.equal(await examples.locator('tbody tr').count(), pages[report.selected_model][outcome].items.length, 'valid examples remain available')
  } finally {
    await page.unroute(apiPattern, handler)
    syntheticFailurePhase = false
  }
  return ['cached_report_503', 'cached_examples_503', 'evidence_503']
}

async function main() {
  const { report, parents, pages } = await inspectApi()
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const screenshotPaths = []
  const uiSamples = {}
  let regressionChecks
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
    await context.route('**/*', async (route) => {
      const request = route.request()
      if (request.method() !== 'GET') {
        diagnostics.forbiddenRequests.push(`${request.method()} ${request.url()}`)
        await route.abort('blockedbyclient')
      } else await route.continue()
    })
    const page = await context.newPage()
    page.on('pageerror', (error) => diagnostics.browserErrors.push(error.message))
    page.on('console', (message) => {
      if (message.type() !== 'error') return
      const expected503 = message.text().includes('503')
        && (expectedSyntheticFailures.has(message.location().url) || syntheticFailurePhase)
      if (!expected503) diagnostics.browserErrors.push(message.text())
    })
    page.on('requestfailed', (request) => {
      if (request.failure()?.errorText !== 'net::ERR_ABORTED') diagnostics.failedRequests.push(`${request.url()}: ${request.failure()?.errorText}`)
    })
    page.on('response', (response) => {
      if (response.status() >= 400 && !(response.status() === 503 && expectedSyntheticFailures.has(response.url()))) {
        diagnostics.browserErrors.push(`HTTP ${response.status()} ${response.url()}`)
      }
    })
    await Promise.all([uiResponse(page, 'report', 'v4'), uiResponse(page, 'examples', 'v4', { outcome: 'fp', page_size: '5' }),
      page.goto(base + '/hoca-demo?version=v4', { waitUntil: 'domcontentloaded' })])
    await checkUiReport(page, report, 'v4')
    let currentOutcome = 'fp'
    const examples = page.locator('section[aria-labelledby="examples-title"]')
    async function chooseOutcome(outcome) {
      const button = page.getByRole('group', { name: 'Belge sonuç türü' }).getByRole('button', { name: new RegExp(`^${outcome.toUpperCase()}`) })
      if (currentOutcome !== outcome) {
        await Promise.all([uiResponse(page, 'examples', 'v4', { outcome, page_size: '5' }), button.click()])
        currentOutcome = outcome
      }
      const expected = pages[report.selected_model][outcome]
      await visibleText(examples, `İlk ${integer(expected.items.length)} örnek / ${integer(expected.total)} belge · ${({ tp: 'Doğru alarm', fp: 'Yanlış alarm', fn: 'Kaçırılan pozitif', tn: 'Doğru negatif' })[outcome]}`)
      assert.equal(await button.getAttribute('aria-pressed'), 'true')
      assert.ok(normalized(await button.innerText()).endsWith(integer(expected.total)), `${outcome}: button count differs from report`)
      const rows = examples.locator('table').first().locator('tbody tr')
      assert.equal(await rows.count(), expected.items.length, `${outcome}: five-sample cap`)
      for (const [index, item] of expected.items.entries()) assert.equal(await rows.nth(index).locator('th[scope="row"]').innerText(), item.document_id)
      return expected
    }
    let panel, evidence
    for (const outcome of outcomes) {
      const expected = await chooseOutcome(outcome)
      if (!expected.items.length) { uiSamples[outcome] = 0; continue }
      const item = expected.items[0]
      evidence = await getEvidence('v4', item.document_id, report.selected_model)
      await Promise.all([uiResponse(page, `evidence/${encodeURIComponent(item.document_id)}`, 'v4', { model: 'selected' }),
        examples.locator('table').first().locator('tbody tr').first().getByRole('button', { name: 'Aç', exact: true }).click()])
      panel = await checkUiEvidence(page, item, evidence)
      uiSamples[outcome] = expected.items.length
    }
    await Promise.all([uiResponse(page, 'report', 'v3'), uiResponse(page, 'examples', 'v3', { outcome: currentOutcome }),
      page.getByRole('button', { name: 'ERPsim V3', exact: true }).click()])
    await checkUiReport(page, parents.v3, 'v3')
    assert.equal(await page.getByText('BELGE KANITI', { exact: true }).count(), 0, 'version switch must clear selected evidence')
    await Promise.all([uiResponse(page, 'report', 'v4'), uiResponse(page, 'examples', 'v4', { outcome: currentOutcome }),
      page.getByRole('button', { name: 'ERPsim V4', exact: true }).click()])
    await checkUiReport(page, report, 'v4')
    assert.equal(await page.getByText('BELGE KANITI', { exact: true }).count(), 0, 'returning to v4 must keep evidence cleared')
    const sourceOutcome = outcomes.find((outcome) => pages[report.selected_model][outcome].items.length)
    const sourcePage = await chooseOutcome(sourceOutcome)
    const item = sourcePage.items[0]
    evidence = await getEvidence('v4', item.document_id, report.selected_model)
    await Promise.all([uiResponse(page, `evidence/${encodeURIComponent(item.document_id)}`, 'v4', { model: 'selected' }),
      examples.locator('table').first().locator('tbody tr').first().getByRole('button', { name: 'Aç', exact: true }).click()])
    panel = await checkUiEvidence(page, item, evidence)
    await expandSource(panel, evidence)
    const outputDirectory = path.resolve(__dirname, '..', '..', 'outputs')
    if (screenshotsEnabled) {
      assert.equal(path.dirname(outputDirectory), path.resolve(__dirname, '..', '..'), 'screenshot output stays in workspace')
      await fs.mkdir(outputDirectory, { recursive: true })
      const desktop = path.join(outputDirectory, 'teacher-demo-desktop.png')
      await page.screenshot({ path: desktop, fullPage: true })
      screenshotPaths.push(desktop)
    }
    await page.setViewportSize({ width: 390, height: 844 })
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const width = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, body: document.body.scrollWidth }))
    assert.ok(width.document <= width.viewport + 2 && width.body <= width.viewport + 2, `390px mobile horizontal overflow: ${JSON.stringify(width)}`)
    await page.getByRole('heading', { name: 'Birleşimi oluşturan model skorları', exact: true }).waitFor({ state: 'visible' })
    if (screenshotsEnabled) {
      const mobile = path.join(outputDirectory, 'teacher-demo-mobile.png')
      await page.screenshot({ path: mobile, fullPage: true })
      screenshotPaths.push(mobile)
    }
    assert.deepEqual(diagnostics.forbiddenRequests, [], 'non-GET browser requests forbidden')
    assert.deepEqual(diagnostics.browserErrors, [], 'browser/API errors forbidden')
    assert.deepEqual(diagnostics.failedRequests, [], 'failed browser requests forbidden')
    await page.setViewportSize({ width: 1440, height: 1000 })
    regressionChecks = await checkFailureRegressions(page, report, pages)
    assert.deepEqual(diagnostics.forbiddenRequests, [], 'regressions remain GET-only')
    assert.deepEqual(diagnostics.browserErrors, [], 'only the narrowly simulated 503 errors are expected')
    assert.deepEqual(diagnostics.failedRequests, [], 'regression browser requests must finish or be intentionally cancelled')
  } finally {
    await browser.close()
  }
  return { ok: true, script: 'smoke-teacher-demo', version: report.version, selected_model: report.selected_model,
    candidates_checked: candidates.length, outcome_pages_checked: candidates.length * outcomes.length,
    api_gets: diagnostics.apiGets, component_checks: diagnostics.componentChecks, ui_samples: uiSamples,
    viewport: { mobile_width: 390 }, non_get_requests: 0, browser_errors: 0,
    regression_checks: regressionChecks, synthetic_503_urls: expectedSyntheticFailures.size, screenshots: screenshotPaths }
}

main().then((result) => process.stdout.write(JSON.stringify(result) + '\n')).catch((error) => {
  process.stdout.write(JSON.stringify({ ok: false, script: 'smoke-teacher-demo', error: error.stack ?? String(error), diagnostics }) + '\n')
  process.exitCode = 1
})
