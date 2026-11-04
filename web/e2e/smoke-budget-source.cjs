const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const zlib = require('node:zlib')
const { chromium } = require('playwright-core')
const base = process.argv[2] || 'http://127.0.0.1:8783'
const out = process.env.PROCUREMENT_E2E_OUTPUT || path.resolve(__dirname, '../../output/goal-continuation/budget-browser')
const previousBackup = process.env.PROCUREMENT_LEGACY_BACKUP || path.resolve(__dirname, '../../output/goal-validation/local-application/test-backup.json.gz')

async function main() {
  fs.mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  page.setDefaultTimeout(30000)
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  try {
    const raw = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../../output/goal-continuation/budget-live-payment_excess.json'), 'utf8'))
    const input = structuredClone(raw.input); input.context.data_origin = 'synthetic_demo'; input.provider = 'template'
    input.invoices.forEach(row => { row.status = 'issued' })
    input.payments.forEach(row => { row.status = 'completed' })
    await page.goto(base + '/satin-alma-inceleme')
    await page.getByLabel('ERP aktarım dosyası', { exact: true }).setInputFiles({ name: 'sentetik-butce.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(input)) })
    const run = page.getByRole('button', { name: 'İncelemeyi başlat', exact: true })
    // The empty screen also says "Yüklenen kayıtlar". Wait for the actual
    // asynchronous import before changing provider (which replaces input).
    await page.waitForFunction(() => ![...document.querySelectorAll('button')].find(b => b.textContent === 'İncelemeyi başlat')?.disabled)
    await page.getByRole('checkbox', { name: /Yerel model mevzuat dayanağını ve belge önceliğini seçsin/ }).check()
    const [response] = await Promise.all([
      page.waitForResponse(r => r.url().endsWith('/api/procurement-legal/review') && r.request().method() === 'POST', { timeout: 180000 }),
      run.click(),
    ]); assert.equal(response.status(), 200)
    const result = await response.json()
    fs.writeFileSync(path.join(out, 'review-response.json'), JSON.stringify(result, null, 2))
    assert.equal(result.version, 'procurement_legal_v6')
    assert.equal(result.legal_reasoning.mode, 'llm_selection')
    assert.equal(result.legal_reasoning.attempts, 1)
    const entry = result.legal_reasoning.entries.find(e => e.control === 'payment_repeat')
    assert.equal(entry.state, 'conditional_concern')
    assert.ok(entry.selection.argument_ids.some(id => /:TR-5018-(33|71)$/.test(id)))
    assert.equal(entry.arguments[0].source_excerpts[0].id, '5018-33p1-current')
    const publicLoss = entry.arguments.find(a => a.source_id === 'TR-5018-71')
    assert.equal(publicLoss.state, 'conditional_concern')
    assert.deepEqual(publicLoss.source_excerpts.map(e => e.id), ['5018-71p1', '5018-71p2a'])
    assert.ok(publicLoss.conditional_application.includes('kusur/ihmal'))
    assert.ok(publicLoss.conditional_application.includes('nedensellik'))
    assert.equal(result.legal_validation, false)
    await page.getByRole('tab', { name: 'Mevzuat', exact: true }).click()
    await page.getByText('Yerel model dayanak ve belge önceliği seçti', { exact: true }).waitFor()
    await page.getByRole('heading', { name: '5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu · m. 33 · birinci fıkra', exact: true }).first().waitFor()
    await page.getByText('Resmî metin, tarih ve kapsam dayanağı', { exact: true }).first().click()
    assert.ok(await page.locator('a[href="https://mevzuat.adalet.gov.tr/mevzuat/102938"]').count() > 0)
    await page.screenshot({ path: path.join(out, 'current-budget-basis.png'), fullPage: true })
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false)
    await page.screenshot({ path: path.join(out, 'current-budget-mobile.png'), fullPage: true })
    await page.getByLabel('İnceleme adı', { exact: true }).fill('Güncel 5018 dayanaklı sentetik inceleme')
    await page.getByRole('button', { name: 'İncelemeyi kaydet', exact: true }).click()
    await page.getByRole('link', { name: 'Dosyayı aç', exact: true }).click()
    const currentId = new URL(page.url()).pathname.split('/').pop()
    const reportEvent = page.waitForEvent('popup')
    await page.getByRole('link', { name: 'Yazdır / PDF kaydet', exact: true }).click()
    const report = await reportEvent; await report.waitForLoadState()
    assert.ok(await report.locator('a[href="https://mevzuat.adalet.gov.tr/mevzuat/102938"]').count() > 0)
    assert.ok((await report.locator('body').textContent()).includes('m.33/1'))
    assert.ok((await report.locator('body').textContent()).includes('m.71/2(a)'))
    await report.close()

    const oldBackup = zlib.gunzipSync(fs.readFileSync(previousBackup))
    const old = JSON.parse(oldBackup).cases[0].case
    await page.getByRole('link', { name: 'Yardım ve yedek', exact: true }).click()
    await page.getByLabel('İnceleme yedeği', { exact: true }).setInputFiles(previousBackup)
    await page.getByRole('button', { name: '1 yeni incelemeyi ekle', exact: true }).click()
    await page.getByRole('status').filter({ hasText: /eklendi/ }).waitFor()
    await page.goto(base + '/dosyalar/' + old.id)
    await page.getByRole('heading', { name: old.title, exact: true }).waitFor()
    await page.getByText('Kaynak veya uygulama sürümü değişti', { exact: false }).waitFor()
    const savedOld = await (await page.request.get(base + '/api/operator/cases/' + old.id)).json()
    assert.equal(savedOld.current_compatible, false)
    assert.equal(savedOld.snapshot_sha256, old.snapshot_sha256)
    const oldReportEvent = page.waitForEvent('popup')
    await page.getByRole('link', { name: 'Yazdır / PDF kaydet', exact: true }).click()
    const oldReport = await oldReportEvent; await oldReport.waitForLoadState()
    await oldReport.getByText('Arşiv incelemesi:', { exact: false }).waitFor()
    assert.equal(await oldReport.locator('a[href="https://mevzuat.adalet.gov.tr/mevzuat/102938"]').count(), 0)
    await oldReport.close()
    await page.getByRole('link', { name: 'Kayıtları yeniden incele', exact: true }).click()
    const rerunEvent = page.waitForResponse(r => r.url().endsWith('/api/procurement-legal/review') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).click()
    const rerun = await (await rerunEvent).json()
    assert.equal(rerun.version, 'procurement_legal_v6')
    assert.notEqual(rerun.analysis_sha256, savedOld.snapshot.result.analysis_sha256)
    assert.equal((await (await page.request.get(base + '/api/operator/cases/' + old.id)).json()).snapshot_sha256, old.snapshot_sha256)
    assert.deepEqual(errors, [])
    fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify({ passed: true, real_api: true, real_local_model_posts: 1,
      model_digest: result.legal_reasoning.telemetry.model_digest, engine_sha256: result.engine_sha256,
      registry_sha256: result.source_verification.registry_sha256, current_case_id: currentId,
      current_5018_provision_selected: true, official_link_and_conditional_application_in_report: true,
      old_case_id: old.id, historical_restore_report_and_reanalysis: true, old_snapshot_unchanged: true,
      mobile_no_overflow: true, legal_validation: false, page_errors: errors }, null, 2))
    console.log('PASS: current 5018 legal basis selected by real local model, scoped report, mobile, actual v1.4.3 backup restored/reported/reanalysed without changing its snapshot.')
  } catch (error) {
    fs.writeFileSync(path.join(out, 'failure.txt'), String(error) + '\n\n' + await page.locator('body').innerText())
    await page.screenshot({ path: path.join(out, 'failure.png'), fullPage: true })
    throw error
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
