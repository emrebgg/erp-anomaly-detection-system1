// Real ERPsim V5 learner smoke. The API and browser are restricted to GET requests.
// Optional screenshots are the only files this script writes.
const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const { chromium } = require('playwright-core')

const args = process.argv.slice(2)
const base = (args.find((arg) => !arg.startsWith('--')) ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const screenshotsEnabled = args.includes('--screenshots')
const version = 'v5'
const outcomes = ['tp', 'fp', 'fn', 'tn']
const expectedCandidates = [
  'doc_source_cb_nan_sqrt',
  'doc_source_cb_nan_balanced',
  'doc_source_cb_nan_none',
  'doc_source_lgb_native_balanced',
  'doc_source_xgb_onehot_none',
]
const diagnostics = { apiGets: 0, browserErrors: [], forbiddenRequests: [], failedRequests: [] }
const integer = (value) => value.toLocaleString('tr-TR')
const decimal = (value, digits = 4) => value.toLocaleString('tr-TR', { minimumFractionDigits: digits, maximumFractionDigits: digits })
const decimalOrDash = (value) => value == null ? '–' : decimal(value, 5)
const percent = (value) => value == null ? '–' : `%${(value * 100).toLocaleString('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}`
const show = (value) => value == null || value === '' ? '–'
  : typeof value === 'boolean' ? (value ? 'Evet' : 'Hayır')
    : typeof value === 'object' ? JSON.stringify(value) : String(value)
const normalized = (value) => value.replace(/\s+/g, ' ').trim()
const fieldLabels = {
  record_id: 'Kaynak satır', document_id: 'Muhasebe belgesi', 'amount in local currency': 'Yerel para tutarı',
  quantity: 'Miktar', 'G/L account': 'G/L hesabı', 'account type': 'Hesap türü', transaction: 'İşlem',
  'total stock': 'Toplam stok', 'total value': 'Stok değeri', 'base unit of measure': 'Ölçü birimi', Label: 'Yayıncı etiketi',
}
const labelFor = (key) => fieldLabels[key] ?? key.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toLocaleUpperCase('tr-TR'))

function scoreFlag(score, threshold, flag, label) {
  assert.ok(Number.isFinite(score) && score >= 0 && score <= 1, `${label}: score outside [0,1]`)
  assert.ok(Number.isFinite(threshold) && threshold >= 0 && threshold <= 1, `${label}: invalid threshold`)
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
  const equalMetric = (actual, expected, key) => {
    if (expected == null) assert.equal(actual, null, `${label}.${key}`)
    else assert.ok(Number.isFinite(actual) && Math.abs(actual - expected) <= 1e-12, `${label}.${key}: ${actual} != ${expected}`)
  }
  equalMetric(metric.precision, metric.alarms ? metric.tp / metric.alarms : null, 'precision')
  equalMetric(metric.recall, positives ? metric.tp / positives : null, 'recall')
  const denominator = 2 * metric.tp + metric.fp + metric.fn
  equalMetric(metric.f1, denominator ? 2 * metric.tp / denominator : null, 'f1')
  assert.ok(metric.average_precision == null || Number.isFinite(metric.average_precision), `${label}.average_precision`)
}

async function json(route) {
  diagnostics.apiGets += 1
  const response = await fetch(base + route, { method: 'GET', redirect: 'error', signal: AbortSignal.timeout(180_000) })
  assert.ok(response.ok, `${route}: HTTP ${response.status} ${response.ok ? '' : await response.text()}`)
  return response.json()
}

function evidenceRoute(documentId, model, selectedVersion = version) {
  return `/api/erpsim-context/evidence/${encodeURIComponent(documentId)}?${new URLSearchParams({ version: selectedVersion, model })}`
}

async function inspectApi() {
  const report = await json('/api/erpsim-context/report?version=v5')
  assert.equal(report.version, 'erpsim_learners_v5')
  assert.match(report.analysis_id, /^[0-9a-f]{64}$/)
  assert.deepEqual(report.candidates, expectedCandidates, 'V5 candidate names/order')
  assert.equal(report.new_classifier_fits, 20)
  assert.ok(report.scope_note && report.limitations?.length && report.protocol)
  assert.ok(report.test.documents > 0 && report.test.positive_documents > 0)
  assert.equal(report.test.positive_documents + report.test.documents - report.test.positive_documents, report.test.documents)
  assert.ok(report.development?.documents > 0 && report.oof_metrics && report.thresholds)
  assert.ok(report.document_schema?.categorical?.length && report.document_schema?.numeric?.length)

  const pages = Object.fromEntries(expectedCandidates.map((candidate) => [candidate, {}]))
  const sampleByDocument = new Map()
  for (const candidate of expectedCandidates) {
    assert.ok(Number.isFinite(report.thresholds[candidate]), `${candidate}: missing threshold`)
    checkMetric(report.oof_metrics[candidate], report.development.documents,
      report.development.positive_documents, `${candidate}.oof`)
    checkMetric(report.test.model_metrics[candidate], report.test.documents,
      report.test.positive_documents, `${candidate}.fraud_3`)
    for (const outcome of outcomes) {
      const page = pages[candidate][outcome] = await json(`/api/erpsim-context/examples?${new URLSearchParams({
        version, model: candidate, outcome, page: '1', page_size: '5',
      })}`)
      const metric = report.test.model_metrics[candidate]
      assert.equal(page.analysis_id, report.analysis_id)
      assert.equal(page.model, candidate)
      assert.equal(page.total, metric[outcome], `${candidate}.${outcome}: outcome count`)
      assert.equal(page.page, 1)
      assert.equal(page.page_size, 5)
      assert.equal(page.items.length, Math.min(5, page.total))
      assert.equal(new Set(page.items.map((item) => item.document_id)).size, page.items.length)
      for (const item of page.items) {
        assert.equal(item.is_fraud, outcome === 'tp' || outcome === 'fn')
        assert.equal(item.flag, outcome === 'tp' || outcome === 'fp')
        assert.ok(Number.isInteger(item.source_rows) && item.source_rows > 0)
        assert.ok(Array.isArray(item.positive_scenarios))
        scoreFlag(item.score, report.thresholds[candidate], item.flag, `${candidate}.${outcome}`)
        if (!sampleByDocument.has(item.document_id)) sampleByDocument.set(item.document_id, item)
      }
    }
    assert.equal(outcomes.reduce((sum, outcome) => sum + pages[candidate][outcome].total, 0), report.test.documents,
      `${candidate}: TP+FP+FN+TN population`)
  }

  const item = sampleByDocument.values().next().value
  assert.ok(item, 'V5 examples must include at least one document')
  const evidenceByCandidate = {}
  for (const candidate of expectedCandidates) {
    const evidence = evidenceByCandidate[candidate] = await json(evidenceRoute(item.document_id, candidate))
    assert.equal(evidence.analysis_id, report.analysis_id)
    assert.equal(evidence.document_id, item.document_id)
    assert.equal(evidence.selected_model, candidate)
    assert.equal(evidence.experiment_selected_model, report.selected_model)
    assert.equal(evidence.is_fraud, item.is_fraud, `${candidate}: document label truth`)
    assert.deepEqual(evidence.positive_scenarios, item.positive_scenarios, `${candidate}: scenario truth`)
    assert.equal(evidence.source_rows_total, item.source_rows)
    const ownScore = evidence.model_scores[candidate]
    assert.equal(evidence.score, ownScore?.score, `${candidate}: selected model score`)
    assert.equal(evidence.threshold, report.thresholds[candidate])
    assert.equal(evidence.flag, ownScore?.flag, `${candidate}: selected model flag`)
    assert.equal(ownScore?.threshold, report.thresholds[candidate])
    if (candidate === expectedCandidates[0]) {
      assert.equal(evidence.score, item.score)
      assert.equal(evidence.flag, item.flag)
    }
    scoreFlag(evidence.score, evidence.threshold, evidence.flag, candidate)
    const expectedOutcome = evidence.is_fraud ? (evidence.flag ? 'tp' : 'fn') : (evidence.flag ? 'fp' : 'tn')
    assert.ok(outcomes.includes(expectedOutcome), `${candidate}: focus outcome derivation`)
    assert.equal(evidence.model_input_unit, 'document')
    assert.equal(evidence.pooling_rule, 'document')
    assert.equal(evidence.focus_record_id, null)
    assert.deepEqual(evidence.contributing_record_ids, [], `${candidate}: document learner has no row contributors`)
    assert.deepEqual(Object.keys(evidence.feature_values).sort(),
      [...report.document_schema.categorical, ...report.document_schema.numeric].sort(), `${candidate}: native document inputs`)
    assert.deepEqual(Object.keys(evidence.model_scores).sort(), [...expectedCandidates].sort())
    for (const model of expectedCandidates) {
      const score = evidence.model_scores[model]
      assert.equal(score.threshold, report.thresholds[model])
      scoreFlag(score.score, score.threshold, score.flag, `${candidate}.model_scores.${model}`)
    }

    assert.ok(Array.isArray(evidence.source_rows) && evidence.source_rows.length <= 100, `${candidate}: source evidence cap`)
    assert.equal(evidence.source_rows.length, Math.min(evidence.source_rows_total, 100))
    const recordIds = evidence.source_rows.map((row) => row.record_id)
    assert.ok(recordIds.every(Boolean), `${candidate}: source record identity`)
    assert.equal(new Set(recordIds).size, recordIds.length, `${candidate}: unique source record IDs`)
    for (let index = 0; index < evidence.source_rows.length; index += 1) {
      const row = evidence.source_rows[index]
      assert.equal(row.document_id, item.document_id, 'source row belongs to focus document')
      assert.ok(Object.hasOwn(row, 'Label'), 'source row contains publisher label truth')
      assert.ok(Object.keys(row).length > 1, 'source row contains actual source fields')
      if (index) assert.ok(row.source_row >= evidence.source_rows[index - 1].source_row, 'source evidence preserves row order')
    }
    if (evidence.source_rows_total <= 100) {
      const benign = new Set(['NonFraud', 'Mass_Discount', 'Individual_Discount', 'Scrap'])
      for (const row of evidence.source_rows) assert.equal(row.is_fraud, !benign.has(row.Label), 'publisher scenario label mapping')
      const sourceTruth = evidence.source_rows.some((row) => !benign.has(row.Label))
      assert.equal(evidence.is_fraud, sourceTruth, `${candidate}: all returned source labels support document truth`)
    }
    const attribution = evidence.model_attribution
    assert.equal(attribution.method, 'native_tree_shap')
    assert.equal(attribution.unit, 'raw_log_odds')
    assert.equal(attribution.document_id, evidence.document_id)
    assert.ok(Math.abs(attribution.score - evidence.score) <= 1e-6)
    const reconstructed = attribution.base_value + attribution.other_contribution + attribution.contributions.reduce((sum, item) => sum + item.contribution, 0)
    assert.ok(Math.abs(reconstructed - attribution.raw_margin) <= 1e-5, 'TreeSHAP contributions reconstruct model margin')
    assert.ok(Math.abs(1 / (1 + Math.exp(-attribution.raw_margin)) - evidence.score) <= 1e-6, 'TreeSHAP margin reconstructs model score')
    assert.ok(attribution.contributions.length > 0 && attribution.contributions.length <= 12)
    for (const item of attribution.contributions) assert.ok(Object.hasOwn(evidence.feature_values, item.feature), 'TreeSHAP uses actual model features')
  }

  const first = evidenceByCandidate[expectedCandidates[0]]
  for (const candidate of expectedCandidates.slice(1)) {
    const evidence = evidenceByCandidate[candidate]
    assert.deepEqual(evidence.feature_values, first.feature_values, `${candidate}: common document focus inputs`)
    assert.deepEqual(evidence.model_scores, first.model_scores, `${candidate}: common focus scores for every candidate`)
    assert.deepEqual(evidence.source_rows, first.source_rows, `${candidate}: common source-row evidence`)
    assert.equal(evidence.source_rows_total, first.source_rows_total)
    assert.equal(evidence.is_fraud, first.is_fraud)
    assert.deepEqual(evidence.positive_scenarios, first.positive_scenarios)
  }
  return { report, pages, item, evidenceByCandidate }
}

function uiResponse(page, kind, requestedVersion, extra = {}) {
  return page.waitForResponse((response) => {
    const url = new URL(response.url())
    return response.request().method() === 'GET' && url.pathname === `/api/erpsim-context/${kind}`
      && url.searchParams.get('version') === requestedVersion
      && Object.entries(extra).every(([key, value]) => url.searchParams.get(key) === value)
  }, { timeout: 180_000 })
}

async function visibleText(locator, value) {
  await locator.getByText(value, { exact: true }).first().waitFor({ state: 'visible', timeout: 60_000 })
}

async function checkUiReport(page, report, requestedVersion) {
  const scope = page.locator('section[aria-labelledby="scope-title"]')
  await visibleText(scope, report.scope_note)
  await visibleText(scope, `ERPsim ${requestedVersion.toUpperCase()}`)
  await visibleText(scope, `Tamamlanmış muhasebe belgeleri; ${integer(report.test.documents)} stres belgesi.`)
  const section = page.locator('section[aria-labelledby="model-title"]')
  await visibleText(section, report.selected_model)
  const oof = report.oof_metrics[report.selected_model]
  const stress = report.test.model_metrics[report.selected_model]
  for (const [label, value] of [
    ['OOF precision', percent(oof.precision)], ['OOF recall', percent(oof.recall)],
    ['OOF AP', decimalOrDash(oof.average_precision)], ['Stres AP', decimalOrDash(stress.average_precision)],
  ]) await visibleText(section.getByText(label, { exact: true }).locator('..'), value)
  const counts = section.getByText('Stres precision / recall:', { exact: false })
  assert.equal(normalized(await counts.innerText()),
    `Stres precision / recall: ${percent(stress.precision)} / ${percent(stress.recall)} · ${integer(stress.tp)} TP · ${integer(stress.fp)} FP · ${integer(stress.fn)} FN · ${integer(stress.tn)} TN`)
  const status = (value) => value === true ? 'Karşılandı' : value === false ? 'Karşılanmadı' : 'Raporlanmadı'
  const targetGate = section.getByText('OOF %90 hedefi', { exact: true }).locator('..')
  const priorGate = section.getByText('Önceki modele göre geliştirme kapısı', { exact: true }).locator('..')
  await visibleText(targetGate, status(oof.both_90_targets_met))
  await visibleText(priorGate, status(report.promotion_eligible))
  if (report.prior_oof) {
    await visibleText(priorGate, `OOF F1 / AP / TP: ${decimalOrDash(oof.f1)} / ${decimalOrDash(oof.average_precision)} / ${integer(oof.tp)} · önceki ${decimalOrDash(report.prior_oof.f1)} / ${decimalOrDash(report.prior_oof.average_precision)} / ${integer(report.prior_oof.tp)}`)
  }
  await visibleText(page.locator('footer'), `Analiz kimliği: ${report.analysis_id}`)
  assert.equal(await page.getByRole('button', { name: `ERPsim ${requestedVersion.toUpperCase()}`, exact: true }).getAttribute('aria-pressed'), 'true')
}

async function checkUiEvidence(page, evidence) {
  const heading = page.getByRole('heading', { name: evidence.document_id, exact: true })
  await heading.waitFor({ timeout: 60_000 })
  const panel = heading.locator('xpath=ancestor::div[@aria-live="polite"][1]')
  await visibleText(panel, 'Model kararı')
  await visibleText(panel, 'Yayıncı simülasyon etiketi')
  await visibleText(panel, evidence.is_fraud ? 'Pozitif' : 'Negatif')
  await visibleText(panel, evidence.flag ? 'Alarm' : 'Alarm yok')
  await visibleText(panel, `Skor ${decimal(evidence.score)} · eşik ${decimal(evidence.threshold)}`)
  const attributionSummary = panel.locator('summary').filter({ hasText: /^Model katkıları \(TreeSHAP\)/ })
  await attributionSummary.click()
  const attributionPanel = attributionSummary.locator('..')
  for (const contribution of evidence.model_attribution.contributions) {
    await visibleText(attributionPanel, labelFor(contribution.feature))
  }

  const detailSummary = panel.locator('summary').filter({ hasText: /^Model ayrıntıları/ })
  await detailSummary.click()
  const detail = detailSummary.locator('..')
  for (const [model, value] of Object.entries(evidence.model_scores)) {
    const rendered = `${model} ${decimal(value.score)} / ${decimal(value.threshold)} · ${value.flag ? 'alarm' : 'alarm yok'}`
    assert.ok(normalized(await detail.innerText()).includes(rendered), `${model}: rendered model score/threshold/flag`)
  }
  const featureSummary = detail.locator('summary').filter({ hasText: /^Model özellik değerleri/ })
  await featureSummary.click()
  const featureDetails = featureSummary.locator('..')
  const featureRows = featureDetails.locator('dl > div')
  assert.equal(await featureRows.count(), Object.keys(evidence.feature_values).length, 'rendered native input count')
  const renderedInputs = new Map()
  for (const row of await featureRows.all()) {
    renderedInputs.set(normalized(await row.locator('dt').innerText()), normalized(await row.locator('dd').innerText()))
  }
  for (const [key, value] of Object.entries(evidence.feature_values)) {
    assert.equal(renderedInputs.get(normalized(labelFor(key))), normalized(show(value)), `${key}: displayed model input equals API value`)
  }

  if (evidence.source_rows.length > 10) {
    await panel.getByRole('button', { name: `Tüm dönen satırları aç (${integer(evidence.source_rows.length)})`, exact: true }).click()
  }
  const sourceSummary = panel.locator('summary').filter({ hasText: /^Satırların tüm alanlarını aç$/ })
  await sourceSummary.click()
  const sourceDetails = sourceSummary.locator('..').locator('details').first()
  await sourceDetails.locator('summary').click()
  const sourceRow = evidence.source_rows[0]
  const sourceValues = await sourceDetails.locator('dd').allTextContents()
  assert.deepEqual(sourceValues.map(normalized), Object.values(sourceRow).map((value) => normalized(show(value))),
    'expanded source row shows its actual API values')
  assert.equal(await sourceDetails.locator('dt').count(), Object.keys(sourceRow).length)
  return panel
}

async function main() {
  const { report, pages, item, evidenceByCandidate } = await inspectApi()
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const screenshotPaths = []
  let selectedOutcome = 'fp'
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
    await context.route('**/*', async (route) => {
      if (route.request().method() !== 'GET') {
        diagnostics.forbiddenRequests.push(`${route.request().method()} ${route.request().url()}`)
        return route.abort('blockedbyclient')
      }
      return route.continue()
    })
    const page = await context.newPage()
    page.on('pageerror', (error) => diagnostics.browserErrors.push(error.message))
    page.on('console', (message) => { if (message.type() === 'error') diagnostics.browserErrors.push(message.text()) })
    page.on('requestfailed', (request) => {
      if (request.failure()?.errorText !== 'net::ERR_ABORTED') diagnostics.failedRequests.push(`${request.url()}: ${request.failure()?.errorText}`)
    })
    page.on('response', (response) => {
      if (response.status() >= 400) diagnostics.browserErrors.push(`HTTP ${response.status()} ${response.url()}`)
    })

    await Promise.all([
      uiResponse(page, 'report', 'v5'),
      uiResponse(page, 'examples', 'v5', { outcome: 'fp', page_size: '5' }),
      page.goto(`${base}/hoca-demo?version=v5`, { waitUntil: 'domcontentloaded' }),
    ])
    await checkUiReport(page, report, 'v5')
    const examples = page.locator('section[aria-labelledby="examples-title"]')
    async function chooseOutcome(outcome) {
      const button = page.getByRole('group', { name: 'Belge sonuç türü' }).getByRole('button', { name: new RegExp(`^${outcome.toUpperCase()}`) })
      if (selectedOutcome !== outcome) {
        await Promise.all([uiResponse(page, 'examples', 'v5', { outcome, page_size: '5' }), button.click()])
        selectedOutcome = outcome
      }
      const expected = pages[report.selected_model][outcome]
      await visibleText(examples, `İlk ${integer(expected.items.length)} örnek / ${integer(expected.total)} belge · ${({ tp: 'Doğru alarm', fp: 'Yanlış alarm', fn: 'Kaçırılan pozitif', tn: 'Doğru negatif' })[outcome]}`)
      assert.equal(await button.getAttribute('aria-pressed'), 'true')
      assert.ok(normalized(await button.innerText()).endsWith(integer(expected.total)), `${outcome}: displayed outcome count`)
      const rows = examples.locator('table').first().locator('tbody tr')
      assert.equal(await rows.count(), expected.items.length, `${outcome}: sample cap`)
      for (const [index, expectedItem] of expected.items.entries()) {
        assert.equal(await rows.nth(index).locator('th[scope="row"]').innerText(), expectedItem.document_id)
      }
      return expected
    }

    let focusEvidence
    for (const outcome of outcomes) {
      const expected = await chooseOutcome(outcome)
      if (!expected.items.length) continue
      const candidateItem = expected.items.find((row) => row.document_id === item.document_id)
      if (candidateItem) { focusEvidence = evidenceByCandidate[report.selected_model]; break }
      const firstItem = expected.items[0]
      focusEvidence = await json(evidenceRoute(firstItem.document_id, report.selected_model))
      await Promise.all([uiResponse(page, `evidence/${encodeURIComponent(firstItem.document_id)}`, 'v5', { model: 'selected' }),
        examples.locator('table').first().locator('tbody tr').first().getByRole('button', { name: 'Aç', exact: true }).click()])
      await checkUiEvidence(page, focusEvidence)
      break
    }
    assert.ok(focusEvidence, 'selected model must have an evidence sample')
    if (focusEvidence.document_id !== item.document_id) {
      const rows = examples.locator('table').first().locator('tbody tr')
      const targetRow = rows.filter({ has: page.getByRole('rowheader', { name: item.document_id, exact: true }) })
      if (await targetRow.count()) {
        await Promise.all([uiResponse(page, `evidence/${encodeURIComponent(item.document_id)}`, 'v5', { model: 'selected' }),
          targetRow.getByRole('button', { name: 'Aç', exact: true }).click()])
        focusEvidence = evidenceByCandidate[report.selected_model]
        await checkUiEvidence(page, focusEvidence)
      }
    } else {
      await Promise.all([uiResponse(page, `evidence/${encodeURIComponent(item.document_id)}`, 'v5', { model: 'selected' }),
        examples.locator('table').first().locator('tbody tr').filter({ has: page.getByRole('rowheader', { name: item.document_id, exact: true }) })
          .getByRole('button', { name: 'Aç', exact: true }).click()])
      await checkUiEvidence(page, focusEvidence)
    }

    // Confirm selecting a document is cleared in both directions when changing versions.
    await Promise.all([
      uiResponse(page, 'report', 'v4'),
      uiResponse(page, 'examples', 'v4', { outcome: selectedOutcome, page_size: '5' }),
      page.getByRole('button', { name: 'ERPsim V4', exact: true }).click(),
    ])
    assert.equal(await page.getByText('BELGE KANITI', { exact: true }).count(), 0, 'switch to v4 clears selected evidence')
    await Promise.all([
      uiResponse(page, 'report', 'v5'),
      uiResponse(page, 'examples', 'v5', { outcome: selectedOutcome, page_size: '5' }),
      page.getByRole('button', { name: 'ERPsim V5', exact: true }).click(),
    ])
    await checkUiReport(page, report, 'v5')
    assert.equal(await page.getByText('BELGE KANITI', { exact: true }).count(), 0, 'return to v5 clears selected evidence')

    const resumedItem = pages[report.selected_model][selectedOutcome].items[0]
    const resumedEvidence = await json(evidenceRoute(resumedItem.document_id, report.selected_model))
    await Promise.all([
      uiResponse(page, `evidence/${encodeURIComponent(resumedItem.document_id)}`, 'v5', { model: 'selected' }),
      examples.locator('table').first().locator('tbody tr').first().getByRole('button', { name: 'Aç', exact: true }).click(),
    ])
    const resumedPanel = await checkUiEvidence(page, resumedEvidence)
    // Keep model scores and TreeSHAP open during mobile QA; long model names
    // and contribution rows must fit while source tables scroll internally.
    await resumedPanel.locator('summary').filter({ hasText: /^Model özellik değerleri/ }).click()
    await resumedPanel.locator('summary').filter({ hasText: /^Satırların tüm alanlarını aç$/ }).click()
    await page.evaluate(() => scrollTo(0, 0))

    const screenshotDirectory = path.resolve(__dirname, '..', '..', 'outputs')
    if (screenshotsEnabled) {
      await fs.mkdir(screenshotDirectory, { recursive: true })
      const desktop = path.join(screenshotDirectory, 'teacher-demo-v5-desktop.png')
      await page.screenshot({ path: desktop, fullPage: true })
      screenshotPaths.push(desktop)
    }
    await page.setViewportSize({ width: 390, height: 844 })
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const width = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, body: document.body.scrollWidth }))
    assert.ok(width.document <= width.viewport + 2 && width.body <= width.viewport + 2, `390px horizontal overflow: ${JSON.stringify(width)}`)
    if (screenshotsEnabled) {
      const mobile = path.join(screenshotDirectory, 'teacher-demo-v5-mobile.png')
      await page.screenshot({ path: mobile, fullPage: true })
      screenshotPaths.push(mobile)
    }
    assert.deepEqual(diagnostics.forbiddenRequests, [], 'non-GET browser requests forbidden')
    assert.deepEqual(diagnostics.browserErrors, [], 'browser/API errors forbidden')
    assert.deepEqual(diagnostics.failedRequests, [], 'failed browser requests forbidden except navigation aborts')
  } finally {
    await browser.close()
  }
  return {
    ok: true, script: 'smoke-erpsim-learners-v5', version: report.version, selected_model: report.selected_model,
    candidates_checked: expectedCandidates.length, outcome_pages_checked: expectedCandidates.length * outcomes.length,
    candidate_evidence_checked: expectedCandidates.length, api_gets: diagnostics.apiGets,
    viewport: { mobile_width: 390 }, non_get_requests: 0, browser_errors: 0, screenshots: screenshotPaths,
  }
}

main().then((result) => process.stdout.write(JSON.stringify(result) + '\n')).catch((error) => {
  process.stdout.write(JSON.stringify({ ok: false, script: 'smoke-erpsim-learners-v5', error: error.stack ?? String(error), diagnostics }) + '\n')
  process.exitCode = 1
})
