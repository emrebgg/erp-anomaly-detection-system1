// GET-only ERPsim v1/v2/v3 report, outcome, evidence, and version-switch smoke.
const { chromium } = require('playwright-core')

const base = (process.argv[2] ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const outcomes = ['tp', 'fp', 'fn', 'tn']
const expectedV2Candidates = [
  'doc_context_cb', 'doc_account_cb', 'doc_account_lgb',
  'row_context_cb_max', 'row_context_cb_top2',
  'row_account_cb_max', 'row_account_cb_top2', 'row_account_xgb_max', 'row_account_xgb_top2',
]
const expectedV3Candidates = [
  'doc_source_cb', 'doc_source_account_cb',
  'row_source_cb_max', 'row_source_cb_top2',
  'row_source_account_cb_max', 'row_source_account_cb_top2',
]

async function json(path) {
  const response = await fetch(base + path)
  if (!response.ok) throw new Error(`${path}: ${response.status} ${await response.text()}`)
  return response.json()
}

function closeEnough(a, b) {
  if (a === null || b === null) return a === b
  return Math.abs(a - b) <= 1e-9
}

function checkMetric(metric, label, documents, positives) {
  for (const key of ['precision', 'recall', 'f1', 'average_precision']) {
    if (!(metric[key] === null || Number.isFinite(metric[key]))) throw new Error(`${label}.${key} must be finite or null`)
  }
  for (const key of ['tp', 'fp', 'fn', 'tn', 'alarms', 'records']) {
    if (!Number.isInteger(metric[key]) || metric[key] < 0) throw new Error(`${label}.${key} must be a nonnegative integer`)
  }
  if (metric.records !== documents || metric.tp + metric.fn !== positives || metric.fp + metric.tn !== documents - positives || metric.alarms !== metric.tp + metric.fp) {
    throw new Error(`${label}: confusion totals do not cover the document population`)
  }
  const precision = metric.alarms ? metric.tp / metric.alarms : null
  const recall = positives ? metric.tp / positives : null
  const f1denom = 2 * metric.tp + metric.fp + metric.fn
  const f1 = f1denom ? 2 * metric.tp / f1denom : null
  if (metric.precision !== precision && !closeEnough(metric.precision, precision) ||
      metric.recall !== recall && !closeEnough(metric.recall, recall) ||
      metric.f1 !== f1 && !closeEnough(metric.f1, f1)) {
    throw new Error(`${label}: precision/recall/F1 disagree with confusion counts`)
  }
}

async function inspectVersion(version) {
  const report = await json(`/api/erpsim-context/report?version=${version}`)
  const expectedVersion = ({ v1: 'erpsim_context_v1_utf8', v2: 'erpsim_account_v2', v3: 'erpsim_source_v3' })[version]
  if (!report.analysis_id || report.version !== expectedVersion) {
    throw new Error(`${version}: unexpected report identity/version`)
  }
  if (!report.candidates.includes(report.selected_model)) throw new Error(`${version}: selected model is not a candidate`)
  if (version === 'v2' && (report.candidates.length !== 9 || expectedV2Candidates.some((name) => !report.candidates.includes(name)))) {
    throw new Error('v2 candidate list differs from the nine expected fixed candidates')
  }
  if (version === 'v3' && (report.candidates.length !== 6 || expectedV3Candidates.some((name) => !report.candidates.includes(name)))) {
    throw new Error('v3 candidate list differs from the six expected fixed candidates')
  }
  const sample = {}
  for (const candidate of report.candidates) {
    if (!Number.isFinite(report.thresholds[candidate])) throw new Error(`${candidate}: missing frozen threshold`)
    for (const [label, metric, population, positives] of [
      ['oof', report.oof_metrics[candidate], report.development.documents, report.development.positive_documents],
      ['fraud_3', report.test.model_metrics[candidate], report.test.documents, report.test.positive_documents],
      ['normal_1', report.normal_stress.model_metrics[candidate], report.normal_stress.documents, 0],
    ]) checkMetric(metric, `${version}.${candidate}.${label}`, population, positives)

    for (const outcome of outcomes) {
      const page = await json(`/api/erpsim-context/examples?version=${version}&outcome=${outcome}&page=1&page_size=2&model=${encodeURIComponent(candidate)}`)
      const metric = report.test.model_metrics[candidate]
      if (page.analysis_id !== report.analysis_id || page.model !== candidate || page.total !== metric[outcome] || page.items.length > 2) {
        throw new Error(`${version}/${candidate}/${outcome}: examples disagree with report metrics`)
      }
      for (const item of page.items) {
        const positive = outcome === 'tp' || outcome === 'fn'
        const flag = outcome === 'tp' || outcome === 'fp'
        if (item.is_fraud !== positive || item.flag !== flag || !Number.isFinite(item.score) || !item.document_id) {
          throw new Error(`${version}/${candidate}/${outcome}: malformed or inconsistent example`)
        }
      }
      if (page.items.length && !sample[candidate]) sample[candidate] = { outcome, item: page.items[0] }
    }

    if (!sample[candidate]) throw new Error(`${version}/${candidate}: no evidence example found`)
    const { outcome, item } = sample[candidate]
    const evidence = await json(`/api/erpsim-context/evidence/${encodeURIComponent(item.document_id)}?version=${version}&model=${encodeURIComponent(candidate)}`)
    if (evidence.analysis_id !== report.analysis_id || evidence.document_id !== item.document_id ||
        evidence.score !== item.score || evidence.flag !== item.flag || evidence.is_fraud !== item.is_fraud ||
        evidence.selected_model !== candidate || evidence.experiment_selected_model !== report.selected_model) {
      throw new Error(`${version}/${candidate}/${outcome}: evidence disagrees with example or frozen selection`)
    }
    if (Object.keys(evidence.model_scores).sort().join('|') !== [...report.candidates].sort().join('|')) {
      throw new Error(`${version}/${candidate}: evidence omits candidate scores/flags`)
    }
    for (const model of report.candidates) {
      const score = evidence.model_scores[model]
      if (!Number.isFinite(score.score) || score.flag !== (score.score >= score.threshold)) {
        throw new Error(`${version}/${candidate}: invalid score/flag contract for ${model}`)
      }
    }

    if (version === 'v1') {
      if (evidence.model_input_unit !== undefined) throw new Error('v1 evidence must not claim v2/v3 input-unit metadata')
      continue
    }
    const isRow = candidate.startsWith('row_')
    if (isRow) {
      const expectedPooling = candidate.endsWith('_top2') ? 'top_two_mean' : 'max'
      const rows = evidence.source_rows
      const contributors = evidence.contributing_record_ids
      if (evidence.model_input_unit !== 'source_row' || evidence.pooling_rule !== expectedPooling ||
          !evidence.focus_record_id || !Array.isArray(contributors) || !contributors.length ||
          contributors[0] !== evidence.focus_record_id || contributors.length !== Math.min(expectedPooling === 'max' ? 1 : 2, evidence.source_rows_total) ||
          rows.length > 100 || rows.length > evidence.source_rows_total) {
        throw new Error(`${candidate}: row focus/pooling metadata is inconsistent`)
      }
      const sorted = [...rows].sort((a, b) => b.inspection_score - a.inspection_score || a.source_row - b.source_row)
      if (contributors.some((id, index) => id !== sorted[index]?.record_id)) {
        throw new Error(`${candidate}: contributing records are not the top pooled rows`)
      }
      const top = sorted.slice(0, 2)
      const pooled = expectedPooling === 'max'
        ? sorted[0]?.inspection_score
        : top.reduce((sum, row) => sum + row.inspection_score, 0) / top.length
      if (!Number.isFinite(pooled) || !closeEnough(evidence.score, pooled)) throw new Error(`${candidate}: pooled score differs from contributing row scores`)
      if (!evidence.feature_values || !Object.keys(evidence.feature_values).length) throw new Error(`${candidate}: focus-row feature evidence is empty`)
    } else if (evidence.model_input_unit !== 'document' || evidence.pooling_rule !== 'document' || evidence.focus_record_id !== null) {
      throw new Error(`${candidate}: document-input metadata is inconsistent`)
    }
  }
  return { report, sample }
}

async function choose(page, name, option) {
  await page.getByRole('combobox', { name }).click()
  await page.getByRole('option', { name: option, exact: true }).click()
}

async function showEvidence(page, report, candidate, sample) {
  await choose(page, 'İncelenen model', candidate === report.selected_model ? `Deneyde seçilen: ${report.selected_model}` : candidate)
  const selected = sample[candidate]
  const outcomeLabel = ({ tp: 'Doğru alarm', fp: 'Yanlış alarm', fn: 'Kaçırılan pozitif', tn: 'Doğru negatif' })[selected.outcome]
  await choose(page, 'Belge sonucu', new RegExp(outcomeLabel))
  await page.getByRole('button', { name: selected.item.document_id, exact: true }).waitFor({ timeout: 30000 })
  await page.getByRole('button', { name: selected.item.document_id, exact: true }).click()
  await page.getByText(`İncelenen model: ${candidate}`, { exact: false }).last().waitFor({ timeout: 30000 })
}

async function main() {
  const { report: v1, sample: sampleV1 } = await inspectVersion('v1')
  const { report: v2, sample: sampleV2 } = await inspectVersion('v2')
  const { report: v3, sample: sampleV3 } = await inspectVersion('v3')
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
    await page.getByRole('heading', { name: 'Etiketli ERPsim deneyi', exact: true }).waitFor({ timeout: 60000 })
    await page.getByText('Rapor sürümü: erpsim_context_v1_utf8', { exact: true }).waitFor({ timeout: 30000 })
    const v1Model = v1.candidates.find((candidate) => candidate !== v1.selected_model) ?? v1.selected_model
    await showEvidence(page, v1, v1Model, sampleV1)

    await choose(page, 'ERPsim deney sürümü', 'Hesap ve satır modeli v2')
    await page.getByText('Rapor sürümü: erpsim_account_v2', { exact: true }).waitFor({ timeout: 60000 })
    await page.getByText('Belge kanıtını görmek için sonuç listesinden belge seçin.', { exact: true }).waitFor({ timeout: 30000 })
    const modelTrigger = await page.getByRole('combobox', { name: 'İncelenen model' }).innerText()
    const outcomeTrigger = await page.getByRole('combobox', { name: 'Belge sonucu' }).innerText()
    if (!modelTrigger.includes(`Deneyde seçilen: ${v2.selected_model}`) || !outcomeTrigger.includes('Kaçırılan pozitif')) {
      throw new Error('Switching to v2 did not reset the model/outcome/evidence selection')
    }

    const rowTop2 = v2.candidates.find((candidate) => candidate.startsWith('row_') && candidate.endsWith('_top2'))
    await showEvidence(page, v2, rowTop2, sampleV2)
    await page.getByText('Odak satırın model girdileri · nedensel açıklama değildir', { exact: true }).waitFor({ timeout: 30000 })
    await page.getByText('en yüksek iki satır skorunun ortalaması', { exact: false }).waitFor({ timeout: 30000 })
    const evidenceText = await page.getByText('Odak satırın model girdileri · nedensel açıklama değildir', { exact: true }).locator('xpath=..').innerText()
    const apiEvidence = await json(`/api/erpsim-context/evidence/${encodeURIComponent(sampleV2[rowTop2].item.document_id)}?version=v2&model=${encodeURIComponent(rowTop2)}`)
    if (apiEvidence.model_input_unit !== 'source_row' || apiEvidence.pooling_rule !== 'top_two_mean' ||
        !apiEvidence.contributing_record_ids.every((id) => evidenceText.includes(id))) {
      throw new Error('UI row evidence description disagrees with source_row/top_two_mean API contract')
    }

    await choose(page, 'ERPsim deney sürümü', 'Geniş kaynak ve hesap modeli v3')
    await page.getByText('Rapor sürümü: erpsim_source_v3', { exact: true }).waitFor({ timeout: 60000 })
    await page.getByText('Belge kanıtını görmek için sonuç listesinden belge seçin.', { exact: true }).waitFor({ timeout: 30000 })
    const v3ModelTrigger = await page.getByRole('combobox', { name: 'İncelenen model' }).innerText()
    const v3OutcomeTrigger = await page.getByRole('combobox', { name: 'Belge sonucu' }).innerText()
    if (!v3ModelTrigger.includes(`Deneyde seçilen: ${v3.selected_model}`) || !v3OutcomeTrigger.includes('Kaçırılan pozitif')) {
      throw new Error('Switching to v3 did not reset the model/outcome/evidence selection')
    }

    const rowMaxV3 = v3.candidates.find((candidate) => candidate.startsWith('row_') && candidate.endsWith('_max'))
    const rowTop2V3 = v3.candidates.find((candidate) => candidate.startsWith('row_') && candidate.endsWith('_top2'))
    for (const [candidate, pooling, description] of [
      [rowMaxV3, 'max', 'en yüksek satır skoru'],
      [rowTop2V3, 'top_two_mean', 'en yüksek iki satır skorunun ortalaması'],
    ]) {
      await showEvidence(page, v3, candidate, sampleV3)
      await page.getByText('Odak satırın model girdileri · nedensel açıklama değildir', { exact: true }).waitFor({ timeout: 30000 })
      await page.getByText(description, { exact: false }).waitFor({ timeout: 30000 })
      const evidenceText = await page.getByText('Odak satırın model girdileri · nedensel açıklama değildir', { exact: true }).locator('xpath=..').innerText()
      const apiEvidence = await json(`/api/erpsim-context/evidence/${encodeURIComponent(sampleV3[candidate].item.document_id)}?version=v3&model=${encodeURIComponent(candidate)}`)
      if (apiEvidence.model_input_unit !== 'source_row' || apiEvidence.pooling_rule !== pooling ||
          !apiEvidence.contributing_record_ids.every((id) => evidenceText.includes(id))) {
        throw new Error(`UI v3 ${pooling} evidence description disagrees with source-row API contract`)
      }
    }

    await page.setViewportSize({ width: 390, height: 844 })
    const versionTrigger = await page.getByRole('combobox', { name: 'ERPsim deney sürümü' }).innerText()
    if (!versionTrigger.includes('Geniş kaynak ve hesap modeli v3')) throw new Error('Mobile evidence view is not on v3')
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2)
    if (overflow) throw new Error('ERPsim page overflows horizontally at mobile width')
    if (errors.length || writes.length) throw new Error(`Page errors ${errors.join('; ')}; non-GET requests ${writes.join('; ')}`)
    for (const version of ['v1', 'v2', 'v3']) {
      if (!apiRequests.some((url) => url.includes(`/api/erpsim-context/report?version=${version}`))) {
        throw new Error(`UI did not request ${version} report`)
      }
    }
    await page.goto(base + '/etiketli-erpsim?version=v3', { waitUntil: 'domcontentloaded' })
    await page.getByText('Rapor sürümü: erpsim_source_v3', { exact: true }).waitFor({ timeout: 60000 })
    await page.goto(base + '/etiketli-erpsim?version=unknown', { waitUntil: 'domcontentloaded' })
    await page.getByText('Rapor sürümü: erpsim_context_v1_utf8', { exact: true }).waitFor({ timeout: 60000 })
    if (errors.length || writes.length) throw new Error(`Deep-link errors ${errors.join('; ')}; non-GET requests ${writes.join('; ')}`)
    console.log(`ERPsim account smoke passed: v1/v2/v3, all ${v2.candidates.length} v2 and ${v3.candidates.length} v3 candidates, confusion/evidence contract, GET-only`)
  } finally {
    await browser.close()
  }
}

main().catch((error) => { console.error('FAILED:', error.stack); process.exit(1) })
