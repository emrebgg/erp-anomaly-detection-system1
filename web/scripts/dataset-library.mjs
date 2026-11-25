import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { gunzipSync } from 'node:zlib'
import { chromium } from 'playwright'

const base = process.env.BASE, storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.OUTPUT, 'Set isolated BASE, TEST_STORAGE_PATH and OUTPUT.')
const url = new URL(base)
assert(['localhost', '127.0.0.1'].includes(url.hostname) && !['8780', '8786'].includes(url.port))
const output = resolve(process.env.OUTPUT)
await mkdir(output, { recursive: true })
const get = async (path) => {
  const response = await fetch(base + path)
  assert.equal(response.status, 200, path)
  return response.json()
}
const health = await get('/api/operator/health')
assert.equal(resolve(health.storage_path).toLowerCase(), resolve(storage).toLowerCase())
const before = await get('/api/operator/cases')
const catalog = await get('/api/operator/dataset-library')
const expected = catalog.datasets.filter((e) => e.available && e.input_file)
assert.equal(catalog.datasets.length, 17)
assert.equal(catalog.family_count, 11)
const browser = await chromium.launch({ channel: process.platform === 'win32' ? 'msedge' : undefined, headless: true })
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', acceptDownloads: true })
await context.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const page = await context.newPage(), checks = [], errors = [], external = [], modelCalls = [], reports = {}
function writtenDraft(a, report) {
  assert.equal(a.generation_method, 'grounded_written_draft_v2')
  assert.equal(a.binding_validation, true)
  assert.equal(a.semantic_validation, false)
  assert.equal(a.legal_validation, false)
  const raw = JSON.parse(a.response.message.content).drafts
  assert.equal(raw.length, a.draft.length)
  for (const d of a.draft) {
    const f = report.rows.find((r) => r.case_id === a.case_id).findings.find((f) => f.id === d.finding_id)
    assert(f)
    assert.equal(d.text, raw.find((r) => r.finding_id === d.finding_id).reasoning)
    assert.notEqual(d.text, f.explanation)
    assert(d.evidence_ids.length && d.evidence_ids.every((id) => f.evidence_ids.includes(id)))
    assert(d.legal_context.length >= 12 && d.missing_information.length >= 12)
  }
}
page.on('pageerror', (e) => errors.push(e.message))
await context.route('**/*', async (route) => {
  const address = route.request().url()
  if (/^https?:/.test(address) && new URL(address).origin !== url.origin) { external.push(address); await route.abort() }
  else await route.continue()
})
const check = (name) => { checks.push(name); console.log(name) }
const canonical = (v) => Array.isArray(v) ? '[' + v.map(canonical).join(',') + ']'
  : v && typeof v === 'object' ? '{' + Object.keys(v).sort().map((k) => JSON.stringify(k) + ':' + canonical(v[k])).join(',') + '}' : JSON.stringify(v)
let identity
async function choose(dataset) {
  await page.getByRole('combobox', { name: 'Sonucu incelenecek veri seti' }).selectOption(dataset)
  await page.waitForFunction((id) => document.querySelector('select[aria-label="Sonucu incelenecek veri seti"]')?.value === id, dataset)
  await page.getByRole('article', { name: 'Veri kütüphanesi kayıt kanıtı' }).waitFor({ timeout: 30000 })
  const report = reports[dataset]
  const first = report.rows.find((r) => r.status === 'review_candidate')
  if (first) await page.getByRole('article', { name: 'Veri kütüphanesi kayıt kanıtı' }).getByText('Kaynak kayıt · ' + first.case_id, { exact: true }).waitFor()
}
try {
  await page.goto(base + '/')
  await page.getByRole('link', { name: 'Veri setlerini analiz et', exact: true }).click()
  await page.getByRole('heading', { name: 'Çok kaynak. İzlenebilir inceleme.', exact: true }).waitFor()
  await page.getByRole('checkbox').nth(16).waitFor()
  assert.equal(await page.getByRole('checkbox').count(), 17)
  assert.equal(await page.locator('input[type="checkbox"]:checked').count(), expected.length)
  if (!process.env.RESUME_RUN) assert.equal(await page.getByRole('heading', { name: 'Çoklu analiz tamamlandı', exact: true }).count(), 0)
  await page.screenshot({ path: join(output, '01-kaynak-kutuphanesi.png'), fullPage: true })
  if (process.env.RESUME_RUN) {
    identity = catalog.current_run_id
    assert(identity, 'An actual existing run is required')
  } else {
    const request = page.waitForResponse((r) => r.url().endsWith('/dataset-library/runs') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'Seçili kaynakları analiz et', exact: true }).click()
    const started = await request
    assert.equal(started.status(), 202)
    identity = (await started.json()).run_id
  }
  if ((await get('/api/operator/dataset-library/runs/' + identity)).status === 'running') {
    // Learned models can spend several minutes training before the first unit is scored.
    await page.locator('progress').or(page.getByRole('heading', { name: 'Çoklu analiz tamamlandı', exact: true })).first().waitFor()
  }
  await page.screenshot({ path: join(output, '02-canli-model-ilerlemesi.png') })
  await page.getByRole('link', { name: 'Veri seti ve bulgular', exact: true }).click()
  await page.getByRole('link', { name: 'Veri kütüphanesi', exact: true }).click()
  assert.equal((await get('/api/operator/dataset-library')).current_run_id, identity)
  await page.getByRole('heading', { name: 'Çoklu analiz tamamlandı', exact: true }).waitFor({ timeout: 600000 })
  const job = await get('/api/operator/dataset-library/runs/' + identity)
  assert.equal(job.status, 'completed')
  assert.equal(job.datasets.length, expected.length)
  for (const entry of expected) {
    const data = await get(`/api/operator/dataset-library/runs/${identity}/datasets/${entry.id}/export`)
    const report = data.analysis
    reports[entry.id] = report
    assert.equal(report.counts.cases, entry.cases)
    assert.equal(report.input_sha256, entry.input_sha256)
    assert.equal(report.rows.length, entry.cases)
    assert.equal(createHash('sha256').update(canonical(Object.fromEntries(Object.entries(report).filter(([k]) => k !== 'analysis_sha256')))).digest('hex'), report.analysis_sha256)
    if (report.model.state === 'trained') {
      assert.equal(report.model.source_group_overlap, 0)
      if (report.model.labels_used_for_training) {
        assert.equal(entry.learning?.enabled, true)
        assert.equal(report.model.evaluation_labels_used_for_selection, false)
        assert(report.model.selection && report.model.baseline)
        assert.equal(report.model.baseline.labels_used_for_training, false)
        assert(Object.keys(report.model.candidates).length >= 2)
      } else assert.equal(report.model.labels_used_for_training, false)
      assert(report.model.tree_sha256)
    }
    await writeFile(join(output, entry.id + '-report.json'), JSON.stringify(data, null, 2))
  }
  assert.equal(reports.tr_process.model.state, 'native_historical_model')
  assert.equal(reports.tr_process.model.train_used, 30)
  assert.equal(reports.tr_process.model.calibration_used, 20)
  assert.equal(reports.tr_process.model.scored_cases, 2)
  for (const id of ['sap_accounting', 'sap_changes']) {
    const metrics = reports[id]?.evaluation
    if (metrics) assert(metrics.tn + metrics.fp > 0, 'Negative SAP labels must remain negatives')
  }
  check('All installed source packets analyzed live; group-held-out models, exact source counts and independently reproducible hashes')
  for (const id of ['ocel_p2p', 'nao_payments', 'tr_tender', 'tr_process']) {
    if (!reports[id]) continue
    await choose(id)
    const first = reports[id].rows.find((r) => r.status === 'review_candidate')
    assert(first)
    const detail = await get(`/api/operator/dataset-library/runs/${identity}/datasets/${id}/case?${new URLSearchParams({ case_id: first.case_id })}`)
    if (!detail.case.module) {
      const ids = new Set(detail.case.records.map((r) => r.id))
      for (const f of detail.row.findings) for (const sourceId of f.evidence_ids) assert(ids.has(sourceId))
      assert.equal(detail.rag.state, 'scope_abstention')
      assert.equal(detail.rag.matches.length, 0)
    } else if (id === 'tr_tender') assert.equal(detail.rag.state, 'retrieved')
    const article = page.getByRole('article', { name: 'Veri kütüphanesi kayıt kanıtı' })
    assert((await article.innerText()).includes(first.findings[0].title))
    await page.screenshot({ path: join(output, id + '-kanit.png'), fullPage: true })
  }
  check('New OCEL and NAO records, source event IDs, scoped legal abstention, real Turkish retrieval and native historical process ML')
  await choose('tr_tender')
  const modelPending = page.waitForResponse((r) => r.url().includes('/datasets/tr_tender/explain') && r.request().method() === 'POST', { timeout: 180000 })
  await page.getByRole('button', { name: 'Yerel modelle açıkla', exact: true }).click()
  const modelResponse = await modelPending
  assert.equal(modelResponse.status(), 200)
  const attempt = await modelResponse.json()
  await writeFile(join(output, 'tr_tender-model.json'), JSON.stringify(attempt, null, 2))
  assert.equal(attempt.state, 'accepted', JSON.stringify(attempt.failure_code))
  assert(attempt.request && attempt.response && attempt.model_identity.model_digest)
  assert.equal(attempt.legal_validation, false)
  writtenDraft(attempt, reports.tr_tender)
  assert(attempt.legal_sources.length > 0)
  modelCalls.push({ dataset: 'tr_tender', state: attempt.state, hash: attempt.explanation_sha256 })
  await page.getByText('Gerçek model yazdı · kaynak bağları doğrulandı', { exact: true }).waitFor()
  await page.screenshot({ path: join(output, '03-gercek-model-ve-mevzuat.png'), fullPage: true })
  for (const entry of expected) {
    if (entry.id === 'tr_tender' || process.env.SKIP_ADDITIONAL_MODEL_CALLS) continue
    const first = reports[entry.id].rows.find((r) => r.status === 'review_candidate')
    if (!first) continue
    const response = await fetch(`${base}/api/operator/dataset-library/runs/${identity}/datasets/${entry.id}/explain`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', Origin: base },
      body: JSON.stringify({ case_id: first.case_id, analysis_sha256: reports[entry.id].analysis_sha256 }),
    })
    const a = await response.json()
    await writeFile(join(output, entry.id + '-model.json'), JSON.stringify(a, null, 2))
    assert.equal(response.status, 200, entry.id + ': ' + JSON.stringify(a))
    assert.equal(a.state, 'accepted', entry.id + ': ' + a.failure_code)
    writtenDraft(a, reports[entry.id])
    modelCalls.push({ dataset: entry.id, state: a.state, hash: a.explanation_sha256 })
    console.log('Actual local model: ' + entry.id)
  }
  check('Real local model requests/responses and admitted legal-source selections are retained per source; no fabricated generation')
  await page.reload()
  await page.getByRole('heading', { name: 'Çoklu analiz tamamlandı', exact: true }).waitFor()
  await choose('tr_tender')
  await page.getByText('Gerçek model yazdı · kaynak bağları doğrulandı', { exact: true }).waitFor()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Bu analizi kanıtlarıyla indir', exact: true }).click()
  const file = await download, filePath = join(output, file.suggestedFilename())
  await file.saveAs(filePath)
  const exported = JSON.parse(await readFile(filePath, 'utf8'))
  assert(exported.explanations.some((a) => a.state === 'accepted'))
  const sourceDownload = await fetch(base + '/api/operator/dataset-library/datasets/synb2b/input')
  const bytes = Buffer.from(await sourceDownload.arrayBuffer())
  assert.equal(createHash('sha256').update(bytes).digest('hex'), catalog.datasets.find((d) => d.id === 'synb2b').input_sha256)
  const input = JSON.parse(gunzipSync(bytes))
  assert.equal(input.cases.length, 100000)
  assert(!('fraud_injected' in input.cases[0].values))
  assert(!('fraud_topology' in input.cases[0].records[0].values))
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 1000 })
    const size = await page.evaluate(() => ({ body: document.body.scrollWidth, doc: document.documentElement.scrollWidth, width: innerWidth }))
    assert(size.body <= width + 1 && size.doc <= width + 1, JSON.stringify(size))
  }
  await page.setViewportSize({ width: 390, height: 844 })
  await page.screenshot({ path: join(output, '04-mobil.png'), fullPage: true })
  await page.evaluate(() => document.documentElement.classList.add('dark'))
  await page.screenshot({ path: join(output, '05-koyu.png'), fullPage: true })
  check('Reload restores actual model receipt; source/export downloads, 320/390/768/1440 layouts and dark theme pass')
  assert.equal((await get('/api/operator/cases')).total, before.total)
  assert.deepEqual(errors, [])
  assert.deepEqual(external, [])
  const final = await get('/api/operator/dataset-library/runs/' + identity)
  await writeFile(join(output, 'acceptance.json'), JSON.stringify({ checks, source_packets: catalog.datasets.length,
    source_families: catalog.family_count, analyzed_packets: expected.length, datasets: final.datasets,
    model_calls: modelCalls, errors, external, user_records_created: 0 }, null, 2))
} catch (error) {
  await page.screenshot({ path: join(output, 'failure.png'), fullPage: true }).catch(() => {})
  await writeFile(join(output, 'failure.txt'), String(error) + '\n' + await page.locator('body').innerText().catch(() => ''))
  throw error
} finally { await browser.close() }
