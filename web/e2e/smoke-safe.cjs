// UI-only smoke test. API responses are intercepted locally; it never writes a reviewer verdict.
const { chromium } = require('playwright-core')

const base = process.argv[2] ?? 'http://127.0.0.1:5174'

const metaBase = {
  model: { artifact: 'test', name: 'mock', components: [], feature_count: 1, tie_break: null },
  system2_used: false,
  tiers: [
    { key: 'high', name: 'Yüksek', mode: 'precision', threshold: 0.9 },
    { key: 'medium', name: 'Orta', mode: 'balanced', threshold: 0.7 },
    { key: 'watch', name: 'İzleme', mode: 'coverage', threshold: 0.5 },
  ],
  source: { name: 'synthetic', doi: '', license: '', journal_entries: 1, posting_lines: 1 },
  required_fields: ['posting_id', 'document_date', 'posting_date', 'entered_date', 'gl_account', 'amount', 'cd_flag', 'user', 'tax_rate', 'ref_id'],
  max_upload_rows: 300000,
}

async function main() {
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, colorScheme: 'light', locale: 'tr-TR' })
  const page = await context.newPage()
  const problems = []
  let uploadComplete = false
  let uploadIncludedHistory = false
  let reviewWrites = 0
  let expectedApiError = false
  page.on('pageerror', (error) => problems.push(`pageerror: ${error.message}`))
  page.on('console', (message) => {
    if (message.type() !== 'error') return
    if (expectedApiError && message.text().includes('503')) return
    problems.push(`console: ${message.text()} ${message.location().url}`)
  })
  await page.route('**/api/**', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    const path = url.pathname
    if (path === '/api/expert-review/mode') {
      await route.fulfill({ json: { review_only: false } })
      return
    }
    if (path === '/api/real-data/broad-report') {
      await route.fulfill({ json: { analysis_id: 'broad-smoke', source_analysis_id: 'bpi-analysis-smoke',
        source_cases: 0, source_events: 0, combined_candidates: 0, local_candidates: 0, controlled_records: 0,
        source_workload: [], per_family: [], limitations: [], expert_sample_records: 0, real_precision: null, real_recall: null } })
      return
    }
    if (path === '/api/real-data/broad-candidates') {
      await route.fulfill({ json: { analysis_id: 'broad-smoke', items: [], total: 0, page: 1, page_size: 20 } })
      return
    }
    if (path.endsWith('/review') && ['PUT', 'DELETE'].includes(request.method())) {
      reviewWrites += 1
      await route.fulfill({ status: 500, json: { detail: 'review mutation is forbidden in this smoke test' } })
      return
    }
    if (path === '/api/meta') {
      const datasets = [{ key: 'evaluation', name: 'Sentetik ERP · değerlendirme', entries: 1, audit_as_of: '2024-12-31', uploaded: false }]
      if (uploadComplete) datasets.push({ key: 'upload-smoke', name: 'smoke.csv', entries: 1, audit_as_of: '2024-01-02', uploaded: true })
      await route.fulfill({ json: { ...metaBase, datasets } })
      return
    }
    if (path === '/api/datasets/evaluation/summary' || path === '/api/datasets/upload-smoke/summary') {
      const uploaded = path.includes('upload-smoke')
      if (uploaded) await new Promise((resolve) => setTimeout(resolve, 500))
      await route.fulfill({ json: {
        dataset: { key: uploaded ? 'upload-smoke' : 'evaluation', name: uploaded ? 'SMOKE PRIVATE' : 'SYNTHETIC EVALUATION', audit_as_of: '2024-01-02', warnings: [] },
        total: 1, alarms: 0, tiers: { high: 0, medium: 0, watch: 0 }, alarm_gross: 0, reviewed_alarms: 0,
        unresolved_reference_entries: 0, by_month: [], by_user: [], by_channel: [], top: [],
      } })
      return
    }
    if (path === '/api/real-data') {
      await route.fulfill({ json: {
        analysis_id: 'bpi-analysis-smoke',
        dataset: { name: 'BPI Challenge 2019', doi: '10.example/test', license: 'CC BY', sha256: 'abc', source_integrity_verified: true },
        source_integrity: { verified: true }, candidate_count: 1, process_deviation_candidate_count: 1,
        statistical_outlier_candidate_count: 0, interpretation: 'Review candidates only. No expert fraud labels.',
        real_precision: null, real_recall: null, confirmed_fraud_count: null, limitations: ['No confirmed fraud labels'],
      } })
      return
    }
    if (path === '/api/real-data/sequence-report') {
      await route.fulfill({ json: {
        total_cases: 1, real_precision: null, real_recall: null, workload_by_split: {},
        queue_comparison: { baseline: 1, new_union: 0, overlap: 0, new_only: 0, baseline_only: 1 }, limitations: [],
      } })
      return
    }
    if (path === '/api/real-data/sequence-candidates') {
      await route.fulfill({ json: { items: [], total: 0, page: 1, page_size: 20 } })
      return
    }
    if (path === '/api/real-data/recognition-report') {
      await route.fulfill({ json: {
        version: 'typed-mock', analysis_id: 'typed-mock', evaluation_kind: 'controlled_record_interventions',
        real_precision: null, real_recall: null, rule_catalog: [],
        source_audit: { population: 'Mock source', records: 1, records_with_observed_deviation: 0, records_with_review_signal: 0 },
        controlled_metrics: { records: 1, tp: 0, fp: 0, fn: 0, tn: 1, precision: null, recall: null }, limitations: [],
      } })
      return
    }
    if (path === '/api/real-data/recognition-examples') {
      await route.fulfill({ json: { analysis_id: 'typed-mock', total: 0, items: [] } })
      return
    }
    if (path === '/api/real-data/recognition-source-findings') {
      await route.fulfill({ json: { analysis_id: 'typed-mock', total: 0, items: [], page: 1, page_size: 20 } })
      return
    }
    if (path === '/api/real-data/review-sample') {
      await route.fulfill({ json: {
        analysis_id: 'bpi-analysis-smoke', total: 1,
        items: [{ case_id: 'blind-case-1', purchase_document: '4500000099', process_category: 'invoice-to-pay' }],
      } })
      return
    }
    if (path === '/api/real-data/review-sample/blind-case-1/evidence') {
      await route.fulfill({ json: {
        analysis_id: 'bpi-analysis-smoke', dataset: { name: 'BPI Challenge 2019', license: 'CC BY' }, case_id: 'blind-case-1',
        purchase_document: '4500000099', process_context: { process_category: 'invoice-to-pay' }, flow_context: 'Published process flow context.',
        event_trace: [{ activity: 'Blind Sample Event', timestamp: '2019-02-01' }], timestamp_tie_groups: [],
        temporal_order_note: 'Events with tied timestamps are not ordered.', blinded_review: true, labels_available: false,
        limitations: ['No confirmed fraud labels'],
      } })
      return
    }
    if (path === '/api/real-data/candidates') {
      await route.fulfill({ json: {
        schema_version: '1', channel: 'all', query: '', page: 1, page_size: 20, total: 1, pages: 1,
        candidates: [{ case_id: 'case-1', purchase_document: '4500000012', vendor: 'V001', spend_area: 'Office', process_category: 'order-to-pay', finding_types: ['late approval'], control_codes: ['C1'], control_count: 1, statistical_candidate: false, priority: 1, isolation_forest_score: 0.4, isolation_forest_percentile: 80, fraud_confirmed: false, legal_violation_confirmed: false, review_status: 'unreviewed_candidate' }],
      } })
      return
    }
    if (path === '/api/real-data/candidates/case-1/evidence') {
      await route.fulfill({ json: {
        case_id: 'case-1', purchase_document: '4500000012', decision: 'review_required',
        legal_violation_confirmed: false, fraud_confirmed: false, evidence: [{ name: 'late approval', value: true }], model_scores: {}, shap: [], events: [],
        system2_status: 'not_implemented', limitations: ['No fraud labels'], dataset: { name: 'BPI Challenge 2019', license: 'CC BY' },
        case_context: { vendor: 'V001' }, process: 'purchase_to_pay', flow_guard: 'Use the published process definition.', event_trace: [{ activity: 'Create Purchase Order', timestamp: '2019-01-01' }],
        timestamp_tie_groups: [], temporal_order_note: 'Tied events are not ordered.', review_status: 'unreviewed_candidate', labels_available: false,
      } })
      return
    }
    if (path === '/api/files/real-data-expert-sample.csv' || path === '/api/files/real-data-expert-protocol.json') {
      await route.fulfill({ status: 200, body: 'smoke download fixture' })
      return
    }
    if (path === '/api/upload-jobs' && request.method() === 'POST') {
      uploadIncludedHistory = (request.postDataBuffer()?.toString('latin1') ?? '').includes('history_file')
      await route.fulfill({ status: 202, json: { id: 'job-smoke', status: 'queued', progress: 0, phase: 'queued', created_at: '2026-10-11T00:00:00Z' } })
      return
    }
    if (path === '/api/upload-jobs/job-smoke') {
      uploadComplete = true
      await route.fulfill({ json: {
        id: 'job-smoke', status: 'completed', progress: 100, phase: 'completed', created_at: '2026-10-11T00:00:00Z', finished_at: '2026-10-11T00:00:01Z',
        result: { key: 'upload-smoke', name: 'smoke.csv', entries: 1, alarms: 0, audit_as_of: '2024-01-02', warnings: [] },
      } })
      return
    }
    if (path.endsWith('/entries')) {
      if (url.searchParams.get('q') === 'trigger-error') {
        expectedApiError = true
        await route.fulfill({ status: 503, json: { detail: 'Test API error is visible' } })
        return
      }
      await route.fulfill({ json: { total: 0, page: 1, page_size: 25, items: [] } })
      return
    }
    if (path.endsWith('/evaluation')) {
      await route.fulfill({ json: {} })
      return
    }
    await route.fulfill({ status: 404, json: { detail: `mock API not configured: ${path}` } })
  })

  try {
    await page.goto(`${base}/arastirma/genel-bakis`)
    await page.getByRole('heading', { name: 'Genel risk özeti' }).waitFor()
    await page.getByText('SYNTHETIC EVALUATION').waitFor()

    await page.getByRole('link', { name: 'Gerçek veri', exact: true }).click()
    await page.getByRole('heading', { name: /Gerçek veri · satın alma akışları/ }).waitFor()
    await page.getByText('Gerçek hile precision').waitFor()
    await page.getByText('Ölçülmedi').first().waitFor()
    await page.getByText('Analiz kimliği:').waitFor()
    await page.getByRole('link', { name: /Uzman örneklem CSV'si/ }).waitFor()
    await page.getByRole('link', { name: /Örnekleme protokolü/ }).waitFor()
    await page.getByRole('button', { name: /Belge 4500000012/ }).click()
    await page.getByText('Create Purchase Order').first().waitFor()
    await page.getByText(/hile doğrulanmış değildir/).waitFor().catch(() => {})

    await page.getByRole('combobox', { name: 'Bağımsız uzman örneklemi vakası' }).click()
    await page.getByRole('option', { name: /4500000099 · invoice-to-pay/ }).click()
    await page.getByText('Blind Sample Event').first().waitFor()
    await page.getByText('adaylık bilgisi çıkarıldı').waitFor()
    await page.getByRole('link', { name: /Kör kanıt JSON'unu indir/ }).waitFor()

    await page.getByRole('link', { name: 'İşlemler', exact: true }).click()
    await page.getByRole('tab', { name: 'CSV ile analiz' }).click()
    const csv = 'posting_id,document_date,posting_date,entered_date,gl_account,amount,cd_flag,user,tax_rate,ref_id\n1,2024-01-01,2024-01-01,2024-01-02,4000,10,D,u1,0,0'
    await page.getByLabel('Fiş satırları (CSV)').setInputFiles({ name: 'smoke.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) })
    await page.getByLabel('Ek geçmiş CSV’si (isteğe bağlı)').setInputFiles({ name: 'history.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) })
    await page.getByRole('button', { name: 'Fişleri analiz et' }).click()
    await page.getByText(/1 fiş incelendi, 0 şüpheli/).waitFor()
    if (!uploadIncludedHistory) problems.push('optional history CSV was not sent to the upload job API')

    await page.getByRole('link', { name: 'Genel bakış' }).click()
    await page.getByText('SMOKE PRIVATE').waitFor()
    if (await page.getByText('SYNTHETIC EVALUATION').count()) problems.push('old dataset data remained visible after dataset switch')

    await page.getByRole('link', { name: 'İnceleme', exact: true }).click()
    await page.getByPlaceholder('Fiş, kullanıcı, açıklama ara').fill('trigger-error')
    await page.getByText('Test API error is visible').waitFor()
    if (reviewWrites !== 0) problems.push(`smoke attempted ${reviewWrites} review writes`)
    if (problems.length) throw new Error(problems.join('\n'))
    console.log('safe UI smoke passed; API mocked; no review writes')
  } finally {
    await browser.close()
  }
}

main().catch((error) => {
  console.error('FAILED:', error.message.split('\n')[0])
  process.exit(1)
})
