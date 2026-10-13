// GET-only evaluation of the pinned publisher-labelled SAP simulation.
const { chromium } = require('playwright-core')
const base = process.argv[2] ?? 'http://127.0.0.1:8000'
const versions = ['v1', 'v2']

function versioned(path, version) {
  return `${path}${path.includes('?') ? '&' : '?'}version=${version}`
}

async function json(path, version) {
  const target = versioned(path, version)
  const response = await fetch(base + target)
  if (!response.ok) throw new Error(`${target}: ${response.status} ${await response.text()}`)
  return response.json()
}

async function main() {
  const reports = {}
  const seenRoutes = new Set()
  for (const version of versions) {
    const report = await json('/api/labeled-erp/report', version)
    reports[version] = report
    if (report.active_version !== version) throw new Error(`${version} report served as ${report.active_version}`)
    if (report.evaluation_kind !== 'external_publisher_labels_synthetic_sap' || report.real_company_precision !== null || report.real_company_recall !== null) {
      throw new Error('Simulation labels must not claim real-company accuracy')
    }
    if (version === 'v2' && (report.version !== 'sap_ides_context_v2' || report.study_status !== 'development_after_previous_test_seen')) {
      throw new Error('V2 must be explicitly identified as post-test-seen development')
    }
    const diagnostics = await json('/api/labeled-erp/diagnostics', version)
    seenRoutes.add(`${version}:diagnostics`)
    if (diagnostics.parent_analysis_id !== report.analysis_id) throw new Error(`${version} diagnostics parent study mismatch`)

    for (const table of report.tables) {
      const metrics = table.model_metrics[table.selected_model]
      if (metrics.tp + metrics.fn !== table.test_positives || metrics.tp + metrics.fp + metrics.fn + metrics.tn !== table.test_rows) {
        throw new Error(`${version} ${table.table}: incomplete labelled test denominator`)
      }
      const diagnostic = diagnostics.tables.find(item => item.table === table.table)
      if (!diagnostic || diagnostic.false_positive_rows !== metrics.fp || diagnostic.false_negative_rows !== metrics.fn) {
        throw new Error(`${version} ${table.table}: post-test error counts differ from frozen decisions`)
      }
      if (version === 'v2') {
        const folds = table.grouped_development?.folds ?? []
        if (folds.length !== 5) throw new Error(`${table.table}: expected five grouped development folds`)
        const templateIds = folds.flatMap(fold => fold.partitions.test.templates)
        if (templateIds.length !== 22 || new Set(templateIds).size !== 22) {
          throw new Error(`${table.table}: grouped test folds do not cover each source template exactly once`)
        }
      }
      for (const outcome of ['tp', 'fp', 'fn', 'tn']) {
        const rows = await json(`/api/labeled-erp/examples?table=${table.table}&outcome=${outcome}&page_size=2`, version)
        seenRoutes.add(`${version}:examples`)
        if (rows.total !== metrics[outcome]) throw new Error(`${version} ${table.table} ${outcome} count differs`)
        if (!rows.items.length) continue
        const row = rows.items[0]
        const evidence = await json(`/api/labeled-erp/evidence/${table.table}/${encodeURIComponent(row.row_id)}`, version)
        seenRoutes.add(`${version}:evidence`)
        if (evidence.analysis_id !== report.analysis_id || evidence.truth.label !== row.label || evidence.prediction.predicted !== row.predicted || evidence.prediction.score !== row.score) {
          throw new Error(`${version}: source-label/prediction evidence mismatch`)
        }
        if (Object.keys(evidence.features).some(key => /fraud|label|prozess|^_/.test(key.toLowerCase()))) {
          throw new Error(`${version}: label/template field leaks into features`)
        }
      }
    }
  }
  for (const version of versions) {
    for (const route of ['diagnostics', 'examples', 'evidence']) {
      if (!seenRoutes.has(`${version}:${route}`)) throw new Error(`Missing versioned ${route} coverage for ${version}`)
    }
  }

  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  const errors = [], writes = [], apiRequests = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => {
    if (!['GET', 'HEAD'].includes(request.method())) writes.push(request.method() + ' ' + request.url())
    if (request.url().includes('/api/labeled-erp/')) apiRequests.push(request.url())
  })
  try {
    await page.goto(base + '/etiketli-erp', { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Etiketli SAP deneyi', exact: true }).waitFor({ timeout: 60000 })
    await page.getByText('Özellik örtüşmesi denetimi', { exact: true }).first().waitFor({ timeout: 60000 })
    await page.getByText('Aynı özellik vektöründe zıt etiketler', { exact: true }).first().waitFor({ timeout: 30000 })
    await page.screenshot({ path: '../outputs/browser_smoke_labeled_overview.png' })

    const v1Row = (await json('/api/labeled-erp/examples?table=accounting&outcome=fn&page_size=1', 'v1')).items[0]
    if (!v1Row) throw new Error('No v1 accounting false negative for source evidence demonstration')
    await page.getByRole('button', { name: v1Row.row_id, exact: true }).click()
    await page.getByText('Model özellikleri', { exact: true }).waitFor({ timeout: 30000 })
    await page.getByText('Kaynak satırın ham alanları', { exact: true }).click()
    await page.getByText('Fraud (2. Label)', { exact: true }).waitFor()
    if (!apiRequests.some(url => url.includes('/api/labeled-erp/evidence/') && new URL(url).searchParams.get('version') === 'v1')) {
      throw new Error('UI did not load source evidence for v1 before the version switch')
    }

    const versionSelect = page.getByRole('combobox', { name: 'SAP deney sürümü' })
    await versionSelect.click()
    await page.getByRole('option', { name: 'SAP IDES bağlam ve 5 kat testi', exact: true }).click()
    await page.getByText('Önceki test sonuçları görüldükten sonra hazırlanmış geliştirme kıyaslaması', { exact: true }).waitFor({ timeout: 30000 })
    await page.getByText('5 katlı şablon geliştirme değerlendirmesi', { exact: true }).first().waitFor({ timeout: 30000 })
    await page.getByText('Kaydın ham alanlarını görmek için listeden bir satır seçin.', { exact: true }).waitFor({ timeout: 30000 })

    await page.getByRole('combobox', { name: 'Sonuç türü' }).click()
    await page.getByRole('option', { name: 'Bulunan pozitifler (TP)', exact: true }).click()
    const row = (await json('/api/labeled-erp/examples?table=accounting&outcome=tp&page_size=1', 'v2')).items[0]
    if (!row) throw new Error('No v2 accounting true positive for source evidence demonstration')
    await page.getByRole('button', { name: row.row_id, exact: true }).click()
    await page.getByText('Model özellikleri', { exact: true }).waitFor({ timeout: 30000 })
    await page.getByText('Kaynak satırın ham alanları', { exact: true }).click()
    await page.getByText('Fraud (2. Label)', { exact: true }).waitFor()
    await page.screenshot({ path: '../outputs/browser_smoke_labeled_sap_v2.png', fullPage: true })

    await page.getByRole('combobox', { name: 'SAP tablosu' }).click()
    await page.getByRole('option', { name: 'Değişiklik · CDHDR/CDPOS', exact: true }).click()
    const changes = (await json('/api/labeled-erp/examples?table=changes&outcome=tp&page_size=1', 'v2')).items[0]
    if (changes) {
      await page.getByRole('button', { name: changes.row_id, exact: true }).click()
      await page.getByText('Model özellikleri', { exact: true }).waitFor({ timeout: 30000 })
    }

    await page.setViewportSize({ width: 390, height: 844 })
    await page.goto(base + '/etiketli-erp', { waitUntil: 'domcontentloaded' })
    await page.getByText('Özellik örtüşmesi denetimi', { exact: true }).first().waitFor({ timeout: 30000 })
    await page.getByText('Aynı özellik vektöründe zıt etiketler', { exact: true }).last().waitFor({ timeout: 30000 })
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2)
    if (overflow) throw new Error('Mobile page overflows horizontally')
    await page.screenshot({ path: '../outputs/browser_smoke_labeled_mobile.png' })

    const requestedVersions = new Set(apiRequests.map(url => new URL(url).searchParams.get('version')).filter(Boolean))
    if (!requestedVersions.has('v1') || !requestedVersions.has('v2')) throw new Error('UI requests do not cover both explicitly selected versions')
    for (const path of ['report', 'diagnostics', 'examples', 'evidence']) {
      for (const version of versions) {
        if (!apiRequests.some(url => url.includes(`/api/labeled-erp/${path}`) && new URL(url).searchParams.get('version') === version)) {
          throw new Error(`UI did not request ${path} for ${version}`)
        }
      }
    }
    if (errors.length || writes.length) throw new Error(`Page errors ${errors.join('; ')}; writes ${writes.join('; ')}`)
    console.log('Labelled SAP smoke passed: explicit v1/v2 API, grouped folds, evidence variants, version switch, GET-only UI')
  } finally {
    await browser.close()
  }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
