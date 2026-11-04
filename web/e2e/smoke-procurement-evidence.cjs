const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8775').replace(/\/$/, '')
const digest = value => createHash('sha256').update(JSON.stringify(value)).digest('hex')
function keys(value) { return Array.isArray(value) ? value.flatMap(keys) : value && typeof value === 'object' ? Object.entries(value).flatMap(([k, v]) => [k, ...keys(v)]) : [] }
async function main() {
  const output = path.resolve(__dirname, '../../output/playwright/procurement-evidence')
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', acceptDownloads: true })
  const page = await context.newPage(); page.setDefaultTimeout(45000)
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  let reviewCalls = 0; page.on('request', r => { if (r.url().endsWith('/api/procurement-legal/review') && r.method() === 'POST') reviewCalls++ })
  try {
    async function getCase(source, view, family='all') {
      const r = await context.request.get(`${base}/api/procurement-legal/model-cases?source=${source}&view=${view}&family=${family}&limit=1`)
      assert.equal(r.status(), 200); return (await r.json()).rows[0]
    }
    async function prepare(row) {
      await page.goto(`${base}/satin-alma-inceleme?cohort=${row.cohort}&identity=${row.case_id}`)
      await page.getByText('Modelden aktarılan kayıt', { exact: true }).waitFor()
    }
    async function review() {
      const response = page.waitForResponse(r => r.url().endsWith('/api/procurement-legal/review') && r.request().method() === 'POST')
      await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).click()
      const r = await response; assert.equal(r.status(), 200); await page.getByTestId('procurement-results').waitFor(); return r.json()
    }
    const normal = await getCase('synb2b', 'without_alarm', 'normal')
    await prepare(normal); const normalResult = await review()
    assert.equal(normalResult.model_review.decision_status, 'no_signal')
    assert.equal(await page.getByTestId('finding-list-item').count(), 0)
    await page.getByText(/^Kaynak kayıtları ·/).click(); await page.getByTestId('evidence-records').waitFor()
    assert.ok(await page.getByTestId('evidence-record').count() > 0)
    if (normalResult.evidence.length > 1) {
      const id = normalResult.evidence.find(e => e.source_record?.role === 'primary').source_record.id
      await page.getByLabel('Kaynak kayıtlarda ara', { exact: true }).fill(id)
      assert.ok(await page.getByTestId('evidence-record').count() > 0)
    }
    await page.getByTestId('evidence-record').first().locator('summary').click()
    await page.getByText(/UTC · kaynak:/).first().waitFor()
    await page.screenshot({ path: path.join(output, 'normal-records.png'), fullPage: true })
    await page.getByText('Uzman değerlendirmesi için paket hazırla', { exact: true }).click()
    async function download(name) {
      const pending = page.waitForEvent('download'); await page.getByRole('button', { name: 'Uzman paketini indir', exact: true }).click()
      const file = await pending; const destination = path.join(output, name); await file.saveAs(destination)
      return JSON.parse(fs.readFileSync(destination, 'utf8'))
    }
    const callsBeforeExport = reviewCalls
    const blind = await download('records-only.json')
    assert.equal(blind.model_outputs_hidden, true); assert.equal(blind.mode, 'records_only'); assert.equal(blind.analysis, undefined)
    assert.equal(blind.integrity.evidence_sha256, digest(blind.evidence)); assert.equal(blind.integrity.analysis_snapshot_sha256, null)
    assert.equal(blind.evidence.case_reference.engine_sha256, normalResult.engine_sha256)
    assert.equal(blind.evidence.records.length, normalResult.evidence.length)
    for (const forbidden of ['target_score','threshold','predicted_class','target_alarm','claims','fact_ids']) assert.equal(keys(blind).includes(forbidden), false, forbidden)
    assert.deepEqual(blind.review.findings, [])
    assert.equal(keys(blind.evidence).includes('findings'), false)
    assert.equal(blind.review.case_assessment.operational_signal, null); assert.equal(blind.review.reviewer.name, null)
    assert.equal(blind.expert_validated, false); assert.equal(blind.selection_is_independent, false); assert.equal(blind.legal_accuracy, null)
    await page.getByLabel('Uzman paketinin içeriği', { exact: true }).selectOption('reasoning_review')
    const full = await download('reasoning-review.json')
    assert.equal(full.model_outputs_hidden, false); assert.deepEqual(full.analysis.explanation, normalResult.explanation)
    assert.equal(full.integrity.analysis_snapshot_sha256, digest(full.analysis))
    assert.equal(full.integrity.evidence_sha256, digest(full.evidence)); assert.equal(reviewCalls, callsBeforeExport)
    full.review.case_assessment.notes='Manual expert note'; assert.equal(full.integrity.evidence_sha256, digest(full.evidence))
    full.evidence.records[0].fields.corrupted = true; assert.notEqual(full.integrity.evidence_sha256, digest(full.evidence))
    const alarm = await getCase('finrca', 'alarms'); await prepare(alarm); const alarmResult = await review()
    assert.ok(alarmResult.model_review.record_count > alarmResult.model_review.primary_record_count)
    const sourceIds = alarmResult.evidence.filter(e => e.source_record?.role === 'primary').map(e => e.id)
    for (const f of alarmResult.facts.filter(f => f.label.startsWith('Modelin') || f.label.startsWith('Kilitli'))) assert.deepEqual(f.evidence_ids, sourceIds)
    await page.getByRole('tab', { name: /^Kayıtlar/ }).click()
    assert.equal(await page.getByTestId('evidence-record').count(), Math.min(10, sourceIds.length))
    const truncated = structuredClone(alarmResult)
    const table = truncated.evidence[0].source_record.table
    const returned = truncated.evidence.filter(e => e.source_record?.table === table).length
    truncated.model_review.retrieval_truncated = [{ table, returned, available: returned+50 }]
    await page.route('**/api/procurement-legal/review', route => route.fulfill({ json: truncated }))
    await prepare(alarm); await review(); await page.getByTestId('retrieval-truncation').waitFor()
    await page.unroute('**/api/procurement-legal/review')
    // Explicitly simulated abstention: the locked datasets currently contain none.
    const abstention = structuredClone(alarmResult)
    abstention.model_review.system1.predicted_class = 'insufficient_evidence'; abstention.model_review.system1.target_alarm = false
    abstention.model_review.decision_status = 'insufficient_evidence'
    const control = abstention.controls.find(c => c.id === 'model_alarm'); control.status = 'insufficient_evidence'; control.evaluated=0; control.excluded=1
    const finding = abstention.findings.find(f => f.control === 'model_alarm'); finding.status='insufficient_evidence'; finding.title='Modelin değerlendiremediği kayıt'
    finding.observation='Model bu kayıt için yeterli değerlendirme üretemedi; alarm yokluğu normal kayıt sonucu sayılmadı.'
    abstention.explanation.claims.find(c => c.finding_id === finding.id).statement=finding.observation
    abstention.facts.find(f => f.label === 'Modelin önerdiği sınıf').value='Yetersiz kanıt'
    await page.route('**/api/procurement-legal/review', route => route.fulfill({ json: abstention }))
    await prepare(alarm); await review(); await page.getByTestId('model-decision-summary').filter({ hasText: 'Model değerlendiremedi' }).waitFor()
    assert.equal(await page.getByTestId('finding-list-item').filter({ hasText: 'Kanıt eksik' }).count(), 1)
    await page.unroute('**/api/procurement-legal/review')
    for (const kind of ['wrong_status','bad_claim','truncation_count']) {
      const corrupted = structuredClone(kind === 'wrong_status' ? abstention : alarmResult)
      if (kind === 'wrong_status') corrupted.controls.find(c => c.id === 'model_alarm').status = 'no_signal'
      if (kind === 'bad_claim') corrupted.explanation.claims[0].fact_ids = ['F_DOES_NOT_EXIST']
      if (kind === 'truncation_count') corrupted.model_review.retrieval_truncated = [{table,available:returned+50,returned:returned+1}]
      await page.route('**/api/procurement-legal/review', route => route.fulfill({ json: corrupted }))
      await prepare(alarm); await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).click()
      await page.getByRole('alert').waitFor(); assert.equal(await page.getByTestId('procurement-results').count(), 0)
      await page.unroute('**/api/procurement-legal/review')
    }
    await page.setViewportSize({ width: 390, height: 844 })
    await prepare(normal); await review(); await page.getByText(/^Kaynak kayıtları ·/).click()
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
    await page.screenshot({ path: path.join(output, 'mobile-records.png'), fullPage: true })
    assert.deepEqual(errors, [])
    const summary = {passed:true,real_api:true,normal_evidence_access:true,primary_only_fact_links:true,source_search:true,
      utc_timestamp_display:true,records_only_export:true,reasoning_export:true,blank_human_annotations:true,
      evidence_hash_verified:true,analysis_snapshot_hash_verified:true,no_extra_model_calls:true,
      simulated_abstention_not_promoted:true,simulated_truncation_visible:true,invalid_metadata_or_claims_hidden:true,
      native_abstentions_in_locked_data:0,mobile_width:390,horizontal_overflow:false,page_errors:errors}
    fs.writeFileSync(path.join(output,'result.json'),JSON.stringify(summary,null,2)); console.log(JSON.stringify(summary,null,2))
  } finally {await browser.close()}
}
main().catch(e=>{console.error(e);process.exit(1)})
