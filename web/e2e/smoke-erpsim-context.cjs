// GET-only ERPsim context report, document outcomes, evidence, and responsive UI smoke.
const { chromium } = require('playwright-core')

const base = (process.argv[2] ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const outcomes = ['tp', 'fp', 'fn', 'tn']
const candidates = ['catboost_sqrt', 'lightgbm_sqrt', 'extra_trees', 'tabicl_2']

async function json(path) {
  const response = await fetch(base + path)
  if (!response.ok) throw new Error(`${path}: ${response.status} ${await response.text()}`)
  return response.json()
}

function closeEnough(a, b) {
  return a === null || b === null ? a === b : Math.abs(a - b) <= 1e-9
}

function checkMetric(metric, label, records, positives) {
  for (const key of ['precision', 'recall', 'f1', 'average_precision']) {
    if (!(metric[key] === null || Number.isFinite(metric[key]))) throw new Error(`${label}.${key} must be finite or null`)
  }
  for (const key of ['tp', 'fp', 'fn', 'tn', 'alarms', 'records']) {
    if (!Number.isInteger(metric[key]) || metric[key] < 0) throw new Error(`${label}.${key} must be a nonnegative integer`)
  }
  if (metric.records !== records || metric.tp + metric.fn !== positives || metric.fp + metric.tn !== records - positives || metric.alarms !== metric.tp + metric.fp) {
    throw new Error(`${label}: confusion totals do not match the document population`)
  }
  const precision = metric.alarms ? metric.tp / metric.alarms : null
  const recall = positives ? metric.tp / positives : null
  const f1Denominator = 2 * metric.tp + metric.fp + metric.fn
  const f1 = f1Denominator ? (2 * metric.tp) / f1Denominator : null
  if (!closeEnough(metric.precision, precision) || !closeEnough(metric.recall, recall) || !closeEnough(metric.f1, f1)) {
    throw new Error(`${label}: precision/recall/F1 do not follow the confusion counts`)
  }
  for (const key of ['precision_interval95', 'recall_interval95']) {
    const value = metric[key]
    if (value !== null && (!Array.isArray(value) || value.length !== 2 || value[0] < 0 || value[1] > 1 || value[0] > value[1])) {
      throw new Error(`${label}.${key} must be null or a valid interval`)
    }
  }
}

async function main() {
  const report = await json('/api/erpsim-context/report')
  if (!report.analysis_id || report.evaluation_kind !== 'external_publisher_labels_erpsim_simulation') throw new Error('Unexpected ERPsim study identity/kind')
  if (report.real_company_precision !== null || report.real_company_recall !== null) throw new Error('Simulation metrics cannot claim real-company precision/recall')
  if (report.protocol?.evaluation_status !== 'development_OOF_and_reused_run_stress_after_previous_test_seen') throw new Error('Study must be marked as reused-run development/stress')
  if (!report.scope_note.includes('önceden görülmüş') || !report.limitations.some((item) => /fraud_3.*önceki deneylerde görülmüş/i.test(item))) {
    throw new Error('Report must disclose that fraud_3 was previously seen')
  }
  if (report.selected_model && !report.candidates.includes(report.selected_model)) throw new Error('Selected model is not in the frozen candidate list')
  if (report.candidates.length !== candidates.length || candidates.some((name) => !report.candidates.includes(name))) throw new Error('Candidate list differs from the intended fixed models')
  if (report.development.folds.length !== 3) throw new Error('Expected three document-grouped development folds')
  const foldTrainPositives = report.development.folds.reduce((sum, fold) => sum + fold.train_positive_documents, 0)
  const foldValidationPositives = report.development.folds.reduce((sum, fold) => sum + fold.validation_positive_documents, 0)
  if (foldTrainPositives !== report.development.positive_documents * 2 || foldValidationPositives !== report.development.positive_documents) {
    throw new Error('Grouped fold positive-document totals do not cover each validation document exactly once')
  }
  for (const fold of report.development.folds) {
    if (fold.train_positive_documents <= 0 || fold.validation_positive_documents <= 0 || fold.train_documents <= 0 || fold.validation_documents <= 0) {
      throw new Error(`Fold ${fold.fold} is missing a class or document partition`)
    }
    if (fold.train_positive_documents + fold.validation_positive_documents !== report.development.positive_documents) {
      throw new Error(`Fold ${fold.fold} positive-document partition does not add up`)
    }
  }
  for (const model of report.candidates) {
    if (!Number.isFinite(report.thresholds[model])) throw new Error(`Missing frozen threshold for ${model}`)
    checkMetric(report.oof_metrics[model], `oof_metrics.${model}`, report.development.documents, report.development.positive_documents)
    checkMetric(report.test.model_metrics[model], `test.model_metrics.${model}`, report.test.documents, report.test.positive_documents)
    checkMetric(report.normal_stress.model_metrics[model], `normal_stress.model_metrics.${model}`, report.normal_stress.documents, 0)
  }
  checkMetric(report.baseline.document_metrics, 'baseline.document_metrics', report.baseline.document_metrics.records,
    report.baseline.document_metrics.tp + report.baseline.document_metrics.fn)
  if (report.normal_stress.positive_documents !== 0) throw new Error('Normal stress run must remain negative-only')
  if (report.normal_stress.model_metrics[report.selected_model].recall !== null || report.normal_stress.model_metrics[report.selected_model].average_precision !== null) {
    throw new Error('Recall/AP on negative-only stress should be undefined')
  }
  const scenarioSupport = report.test.scenario_recall.reduce((sum, item) => sum + item.positive_documents, 0)
  if (scenarioSupport !== report.test.positive_documents) throw new Error('Scenario supports do not sum to test positive documents')
  for (const item of report.test.scenario_recall) {
    if (item.detected_documents > item.positive_documents || !closeEnough(item.recall, item.detected_documents / item.positive_documents)) {
      throw new Error(`Invalid document recall for scenario ${item.scenario}`)
    }
  }

  const seenRoutes = new Set(['report'])
  const evidenceByOutcome = {}
  const sampleByModelOutcome = {}
  for (const model of ['selected', ...report.candidates]) {
    const inspectedModel = model === 'selected' ? report.selected_model : model
    const modelMetrics = report.test.model_metrics[inspectedModel]
    for (const outcome of outcomes) {
      const rows = await json(`/api/erpsim-context/examples?outcome=${outcome}&page=1&page_size=2&model=${encodeURIComponent(model)}`)
      seenRoutes.add('examples')
      if (rows.analysis_id !== report.analysis_id || rows.model !== inspectedModel || rows.total !== modelMetrics[outcome] || rows.items.length > 2 || rows.page !== 1 || rows.pages !== Math.max(1, Math.ceil(rows.total / 2))) {
        throw new Error(`${model}/${outcome}: example total/page does not match inspected-model metrics`)
      }
      for (const item of rows.items) {
        if (!item.document_id || !Number.isFinite(item.score) || typeof item.flag !== 'boolean' || typeof item.is_fraud !== 'boolean') throw new Error(`${model}/${outcome}: malformed example document`)
        const expectedFraud = outcome === 'tp' || outcome === 'fn'
        const expectedFlag = outcome === 'tp' || outcome === 'fp'
        if (item.is_fraud !== expectedFraud || item.flag !== expectedFlag) throw new Error(`${model}/${outcome}: example label/prediction does not match requested outcome`)
        if (!Array.isArray(item.positive_scenarios) || !Number.isInteger(item.source_rows) || !Number.isInteger(item.positive_source_rows)) throw new Error(`${model}/${outcome}: incomplete source metadata`)
      }

      if (['fn', 'tp'].includes(outcome) && rows.items.length) {
        const example = rows.items[0]
        sampleByModelOutcome[model] ??= {}
        sampleByModelOutcome[model][outcome] = example.document_id
        const evidence = await json(`/api/erpsim-context/evidence/${encodeURIComponent(example.document_id)}?model=${encodeURIComponent(model)}`)
        seenRoutes.add('evidence')
        if (evidence.analysis_id !== report.analysis_id || evidence.document_id !== example.document_id || evidence.is_fraud !== example.is_fraud || evidence.flag !== example.flag || evidence.score !== example.score || evidence.selected_model !== inspectedModel || evidence.experiment_selected_model !== report.selected_model) {
          throw new Error(`${model}/${outcome}: source evidence disagrees with inspected model or frozen experiment selection`)
        }
        if (evidence.source_rows.length > 100 || evidence.source_rows_total < evidence.source_rows.length || !evidence.feature_values || !evidence.model_scores) {
          throw new Error(`${model}/${outcome}: source evidence is incomplete or exceeds the 100-row cap`)
        }
        if (Object.keys(evidence.model_scores).sort().join('|') !== [...report.candidates].sort().join('|')) throw new Error(`${model}/${outcome}: evidence does not include every candidate score`)
        if (Object.keys(evidence.feature_values).some((key) => /^(label|is_fraud|fraud|document_id|record_id|source_row|belegnummer|position|transaktionsart|erfassungsuhrzeit)$/i.test(key))) {
          throw new Error(`${model}/${outcome}: label or identifying metadata leaked into model feature evidence`)
        }
        if (model === 'selected') evidenceByOutcome[outcome] = example.document_id
      }
    }
  }

  const modeResponse = await fetch(base + '/api/expert-review/mode')
  const reviewOnly = modeResponse.ok ? (await modeResponse.json()).review_only === true : false
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  const errors = [], writes = [], apiRequests = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('request', (request) => {
    if (!['GET', 'HEAD'].includes(request.method())) writes.push(`${request.method()} ${request.url()}`)
    if (request.url().includes('/api/erpsim-context/')) apiRequests.push(request.url())
  })
  try {
    await page.goto(base + '/etiketli-erpsim', { waitUntil: 'domcontentloaded' })
    if (reviewOnly) {
      await page.waitForURL('**/uzman-incelemesi', { timeout: 30000 })
      await page.getByRole('heading', { name: 'Uzman doğrulaması' }).waitFor({ timeout: 30000 })
      if (errors.length || writes.length) throw new Error(`Review-only guard errors ${errors.join('; ')}; non-GET requests ${writes.join('; ')}`)
      console.log('ERPsim context smoke passed review-only navigation guard (GET-only)')
      return
    }
    await page.getByRole('heading', { name: 'Etiketli ERPsim deneyi', exact: true }).waitFor({ timeout: 60000 })
    await page.getByText('Geliştirme OOF ve yeniden kullanılmış koşu stresi · kör test yok', { exact: true }).waitFor({ timeout: 60000 })
    await page.getByText('Geliştirme OOF sonuçları', { exact: true }).waitFor({ timeout: 30000 })
    await page.getByText('Fraud 3 · yeniden kullanılmış koşu karşılaştırması', { exact: true }).waitFor({ timeout: 30000 })
    await page.getByText('Normal 1 · negatif stres', { exact: true }).waitFor({ timeout: 30000 })
    await page.getByText('Seçilen model · belge düzeyi %95 Wilson aralıkları', { exact: true }).waitFor({ timeout: 30000 })
    await page.getByText('Skorlar kalibre edilmiş hile olasılıkları değildir.', { exact: false }).waitFor({ timeout: 30000 })
    await page.getByText('Bu seçim inceleme filtresidir; doğrulamada seçilen deney modelini değiştirmez.', { exact: true }).waitFor({ timeout: 30000 })
    const inspectModel = report.candidates.find((candidate) => candidate !== report.selected_model)
    if (inspectModel) {
      await page.getByRole('combobox', { name: 'İncelenen model' }).click()
      await page.getByRole('option', { name: inspectModel, exact: true }).click()
      await page.getByText(`İncelenen model: ${inspectModel}`, { exact: false }).waitFor({ timeout: 30000 })
      const inspectOutcome = sampleByModelOutcome[inspectModel]?.fn ? 'fn' : 'tp'
      const inspectDocument = sampleByModelOutcome[inspectModel]?.[inspectOutcome]
      if (inspectDocument) {
        await page.getByRole('combobox', { name: 'Belge sonucu' }).click()
        await page.getByRole('option', { name: new RegExp(OUTCOME_LABEL(inspectOutcome)) }).click()
        await page.getByRole('button', { name: inspectDocument, exact: true }).waitFor({ timeout: 30000 })
        await page.getByRole('button', { name: inspectDocument, exact: true }).click()
        await page.getByText(`İncelenen model: ${inspectModel}`, { exact: false }).last().waitFor({ timeout: 30000 })
        await page.getByText(`Deneyde OOF ile seçilen model: ${report.selected_model}.`, { exact: false }).waitFor({ timeout: 30000 })
      }
      await page.getByRole('combobox', { name: 'İncelenen model' }).click()
      await page.getByRole('option', { name: `Deneyde seçilen: ${report.selected_model}`, exact: true }).click()
    }
    const stressCard = page.getByText('Normal 1 · negatif stres', { exact: true }).locator('xpath=ancestor::*[@data-slot="card"][1]')
    const stressHeaders = await stressCard.getByRole('row').first().innerText()
    if (!stressHeaders.includes('Yanlış pozitif (FP)') || !stressHeaders.includes('Alarm oranı') || /Precision|Recall|F1|AP/.test(stressHeaders)) {
      throw new Error(`Negative-only stress columns are not appropriate: ${stressHeaders}`)
    }
    await page.screenshot({ path: '../outputs/browser_smoke_erpsim_context_overview.png', fullPage: true })

    for (const outcome of ['fn', 'tp']) {
      const expected = evidenceByOutcome[outcome]
      await page.getByRole('combobox', { name: 'Belge sonucu' }).click()
      await page.getByRole('option', { name: new RegExp(OUTCOME_LABEL(outcome)) }).click()
      if (!expected) {
        await page.getByText('Bu sonuç türünde belge yok.', { exact: true }).waitFor({ timeout: 30000 })
        continue
      }
      await page.getByRole('button', { name: expected, exact: true }).waitFor({ timeout: 30000 })
      await page.getByRole('button', { name: expected, exact: true }).click()
      await page.getByText('Kaynak kanıtı', { exact: true }).waitFor({ timeout: 30000 })
      await page.getByText('Kullanılan model girdileri · nedensel açıklama değildir', { exact: true }).waitFor({ timeout: 30000 })
      await page.getByRole('heading', { name: /^Ham kaynak satırları/ }).waitFor({ timeout: 30000 })
      if (outcome === 'fn') await page.screenshot({ path: '../outputs/browser_smoke_erpsim_context_fn_evidence.png', fullPage: true })
    }

    await page.setViewportSize({ width: 390, height: 844 })
    await page.goto(base + '/etiketli-erpsim', { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Etiketli ERPsim deneyi', exact: true }).waitFor({ timeout: 60000 })
    await page.getByText('Fraud 3 · yeniden kullanılmış koşu karşılaştırması', { exact: true }).waitFor({ timeout: 30000 })
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2)
    if (overflow) throw new Error('ERPsim context page overflows horizontally at mobile width')
    await page.screenshot({ path: '../outputs/browser_smoke_erpsim_context_mobile.png', fullPage: true })

    for (const route of seenRoutes) {
      if (!apiRequests.some((url) => url.includes(`/api/erpsim-context/${route}`))) throw new Error(`UI did not request ${route}`)
    }
    if (errors.length || writes.length) throw new Error(`Page errors ${errors.join('; ')}; non-GET requests ${writes.join('; ')}`)
    console.log(`ERPsim context smoke passed: ${report.analysis_id}, all model outcomes and evidence, desktop/mobile, GET-only`)
  } finally {
    await browser.close()
  }
}

function OUTCOME_LABEL(outcome) {
  return ({ fn: 'Kaçırılan pozitif', tp: 'Doğru alarm' })[outcome]
}

main().catch((error) => { console.error('FAILED:', error.stack); process.exit(1) })
