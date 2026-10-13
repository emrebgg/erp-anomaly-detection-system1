// Read-only broad BPI review and blinded expert-sample UI smoke.
const { chromium } = require('playwright-core')
const base = process.argv[2] ?? 'http://127.0.0.1:8000'

async function json(path) {
  const response = await fetch(base + path)
  if (!response.ok) throw new Error(`${path}: ${response.status} ${await response.text()}`)
  return response.json()
}

function bindingQuery(sample) {
  return new URLSearchParams({
    sample_id: sample.sample_id,
    source_analysis_id: sample.source_analysis_id,
    detector_analysis_id: sample.detector_analysis_id,
    protocol_version: sample.protocol_version,
    sample_sha256: sample.sample_sha256,
  }).toString()
}

function assertSourceOnly(value, path = '$') {
  if (Array.isArray(value)) return value.forEach((item, index) => assertSourceOnly(item, `${path}[${index}]`))
  if (!value || typeof value !== 'object') return
  for (const [key, child] of Object.entries(value)) {
    if (/^(partition|stratum|predicted_positive|candidate|review_candidate|priority_percentile|model_score|model_scores|score|sequence_candidate|timing_candidate|ood_candidate)$/i.test(key)) {
      throw new Error(`Expert evidence leaks detector/sample field ${path}.${key}`)
    }
    assertSourceOnly(child, `${path}.${key}`)
  }
}

async function main() {
  const report = await json('/api/real-data/broad-report')
  if (report.per_family.length !== 12) throw new Error(`Expected 12 family rows, got ${report.per_family.length}`)
  if (report.source_cases !== 251734 || report.source_events !== 1595923) throw new Error('Broad report source population/event totals do not match the pinned BPI source')
  const timing = await json('/api/real-data/broad-candidates?signal=timing&page=1&page_size=20')
  if (!timing.items.length || !timing.items.some((item) => item.timing_candidate)) throw new Error('Timing candidate sample is empty')
  const timingCase = await json(`/api/real-data/broad-cases/${encodeURIComponent(timing.items[0].case_id)}`)
  if (!timingCase.events.length || timingCase.events_truncated || !timingCase.local?.worst_gaps?.length) throw new Error('Timing candidate lacks a complete trace or local gap evidence')
  const traceCsv = await fetch(`${base}/api/real-data/broad-cases/${encodeURIComponent(timing.items[0].case_id)}/events.csv`)
  const csvBody = await traceCsv.text()
  if (!traceCsv.ok || !traceCsv.headers.get('content-type')?.includes('text/csv') || !traceCsv.headers.get('content-disposition')?.includes('events.csv') || !csvBody.trim()) {
    throw new Error(`Verified full-trace CSV download failed: ${traceCsv.status}`)
  }
  const knownCase = await json('/api/real-data/broad-cases/2000013508_00001')
  if (String(knownCase.case?.case_id ?? knownCase.case_id) !== '2000013508_00001') throw new Error('Known arbitrary BPI source case did not resolve')
  const coverage = await json('/api/anomaly-coverage')
  const vatGuarantee = coverage.domains.flatMap((domain) => domain.rows).find((row) => row.id === 'turkish_law')
  if (coverage.all_anomalies_guaranteed !== false || !vatGuarantee || vatGuarantee.status !== 'unavailable' || !vatGuarantee.required_fields.includes('vat_rate')) {
    throw new Error('Coverage endpoint must reject exhaustive guarantees and identify unavailable VAT/legal evidence')
  }

  const sample = await json('/api/expert-review/procurement/sample')
  if (sample.total !== 240 || sample.items.length !== sample.total || sample.detector_analysis_id !== report.analysis_id || !sample.sample_sha256) throw new Error('Frozen expert sample is incomplete or not bound to the active broad detector')
  const query = bindingQuery(sample)
  const metrics = await json(`/api/expert-review/procurement/sample/metrics?${query}`)
  if (metrics.sample_entities !== sample.total || metrics.label_coverage.raw < 0 || metrics.label_coverage.raw > 1 || metrics.adjudicated_entities > sample.total) {
    throw new Error('Expert-review coverage differs from its frozen sample')
  }
  if (metrics.label_coverage.raw === 0 && (metrics.identified_label_precision !== null || metrics.identified_label_recall !== null)) {
    throw new Error('Unlabelled expert sample claims measured accuracy')
  }
  const expertEvidence = await json(`/api/expert-review/procurement/sample/${encodeURIComponent(sample.items[0].entity_id)}/evidence?${query}`)
  assertSourceOnly(expertEvidence)

  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  const errors = [], writes = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('request', (request) => { if (!['GET', 'HEAD'].includes(request.method())) writes.push(`${request.method()} ${request.url()}`) })
  try {
    await page.goto(base + '/gercek-veri', { waitUntil: 'domcontentloaded' })
    await page.getByText('Geniş kapsamlı gerçek veri incelemesi', { exact: true }).waitFor({ timeout: 60000 })
    await page.getByText('Bulgu ailesi', { exact: true }).waitFor({ timeout: 60000 })
    const broad = page.getByText('Birleşik inceleme adayları', { exact: true }).locator('xpath=ancestor::*[@data-slot="card"][1]')
    await broad.getByRole('combobox', { name: 'Sinyal ailesi' }).click()
    await page.getByRole('option', { name: 'Zaman aralığı' }).click()
    await broad.getByRole('button', { name: /^Belge / }).first().click({ timeout: 30000 })
    await page.getByText('En belirgin üç zaman aralığı', { exact: true }).waitFor({ timeout: 30000 })
    await page.getByText(/Kaynak olay izi · .* olay/).waitFor({ timeout: 30000 })
    await page.getByRole('link', { name: 'Tam olay izini indir (CSV)' }).waitFor()
    const timingEvidence = page.getByText(`Vaka kanıtı · ${timing.items[0].case_id}`, { exact: true }).locator('xpath=ancestor::*[@data-slot="card"][1]')
    if (await timingEvidence.locator('details[open]').count()) throw new Error('Raw source event fields should be collapsed by default')
    if (timingCase.events.length > 20) await page.getByText(/Sayfa 1 \/\s*\d+/).waitFor()
    await timingEvidence.screenshot({ path: '../outputs/browser_smoke_broad.png' })

    const sourceSearch = page.getByRole('textbox', { name: 'Kaynak vaka kimliği' })
    await sourceSearch.fill('2000013508_00001')
    await page.getByRole('button', { name: 'Vaka aç' }).click()
    await page.getByText('Vaka kanıtı · 2000013508_00001', { exact: true }).waitFor()
    await page.getByText(/Kaynak olay izi · .* olay/).waitFor({ timeout: 30000 })

    await page.goto(base + '/uzman-incelemesi', { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Uzman doğrulaması' }).waitFor({ timeout: 60000 })
    await page.getByText(new RegExp(`^${sample.total} kayıt ·`)).waitFor({ timeout: 60000 })
    await page.getByRole('button', { name: sample.items[0].entity_id, exact: true }).click()
    await page.getByText('Kaynak kanıtı · ' + sample.items[0].entity_id, { exact: true }).waitFor()
    await page.getByText('Henüz karar yok.', { exact: true }).waitFor()
    await page.getByText('Çözümlenmemiş kayıt', { exact: true }).waitFor()
    await page.getByText('Ağırlıklı örneklem özeti', { exact: true }).locator('xpath=ancestor::*[@data-slot="card"][1]').screenshot({ path: '../outputs/browser_smoke_expert_review.png' })

    await page.goto(base + '/kapsam', { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Anomali kapsamı' }).waitFor({ timeout: 30000 })
    await page.getByText('Tüm anomali türlerini bulma garantisi yoktur', { exact: true }).waitFor()
    const coverageTable = page.getByRole('row', { name: /VUK \/ KDV \/ MASAK işlem ihlali/ })
    await coverageTable.getByText('Veri yok', { exact: true }).waitFor()
    await coverageTable.getByText(/vat_rate/).waitFor()
    if (errors.length || writes.length) throw new Error(`Browser errors: ${errors.join('; ')}; non-GET requests: ${writes.join('; ')}`)
    await coverageTable.screenshot({ path: '../outputs/browser_smoke_coverage.png' })
    console.log(`Broad smoke passed: 12 family counts, timing trace/gaps, arbitrary BPI case, ${sample.total} blinded expert records, non-exhaustive/VAT coverage, no labels written`)
  } finally {
    await browser.close()
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1 })
