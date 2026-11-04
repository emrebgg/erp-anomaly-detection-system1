const { chromium } = require('playwright-core')
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const base = process.env.LINKAGE_BASE || 'http://127.0.0.1:8792'
const root = path.resolve(__dirname, '../../output/goal-linkage-audit')
const out = path.join(root, process.env.LINKAGE_RUN || 'development-browser')
const original = JSON.parse(fs.readFileSync(path.join(root, 'original-v192-case.json'), 'utf8'))

async function main() {
  fs.mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  page.setDefaultTimeout(60000); page.on('dialog', d => d.accept())
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  const results = []
  async function run(name, body, mixed) {
    await page.goto(base + '/odeme-mutabakat')
    const file = path.join(out, name + '-input.json'); fs.writeFileSync(file, JSON.stringify(body, null, 2))
    await page.getByLabel('Ödeme mutabakat aktarım dosyası', { exact: true }).setInputFiles(file)
    await page.waitForFunction(() => ![...document.querySelectorAll('button')].find(b => b.textContent === 'Ödeme mutabakatını incele')?.disabled)
    const pending = page.waitForResponse(r => r.url().endsWith('/api/operator/payments/review') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'Ödeme mutabakatını incele', exact: true }).click()
    const response = await pending; assert.equal(response.status(), 200)
    const result = await response.json(); const value = result.payment_review
    const check = value.checks.find(c => c.control === 'shared_reference')
    assert.equal(check.status, 'no_signal'); assert.equal(check.observation.includes('bu kontrolün dışında'), mixed)
    assert.equal(value.source_promotion_allowed, false)
    assert.equal(value.llm_role, 'follow_up_selection_only')
    assert.equal(value.attempts, 0)
    if (mixed) {
      assert.ok(value.checks.some(c => c.control === 'invoice_payment_total' && c.status === 'insufficient_evidence'))
      await page.getByText(check.observation, { exact: true }).waitFor()
    }
    fs.writeFileSync(path.join(out, name + '-response.json'), JSON.stringify(result, null, 2))
    results.push({ name, status: check.status, observation: check.observation })
    return value
  }
  try {
    const allPosted = structuredClone(original.submitted); allPosted.bank_transactions[1].status = 'posted'
    await run('all-posted', allPosted, false)
    const value = await run('mixed-scope', original.submitted, true)
    await page.getByLabel('İnceleme adı', { exact: true }).fill('Sentetik · ortak referans kapsamı')
    await page.getByRole('button', { name: 'İncelemeyi kaydet', exact: true }).click()
    await page.getByRole('link', { name: 'Dosyayı aç', exact: true }).click()
    const savedURL = page.url(); const id = savedURL.split('/').at(-1)
    const saved = await (await page.request.get(base + '/api/operator/cases/' + id)).json()
    assert.deepEqual(saved.snapshot.result.payment_review, value)
    fs.writeFileSync(path.join(out, 'saved-case.json'), JSON.stringify(saved, null, 2))
    const popup = page.waitForEvent('popup'); await page.getByRole('link', { name: 'Yazdır / PDF kaydet', exact: true }).click()
    const report = await popup; await report.waitForLoadState()
    assert.ok((await report.locator('body').innerText()).includes('Kontrol dışındaki hareketlerin mutabakatı doğrulanmadı'))
    fs.writeFileSync(path.join(out, 'report.html'), await report.content()); await report.close()
    await page.locator('summary').filter({ hasText: 'İnsan değerlendirmesi için dosya hazırla' }).click()
    await page.getByLabel('Değerlendirme dosyasının içeriği', { exact: true }).selectOption('reasoning_review')
    const event = page.waitForEvent('download'); await page.getByRole('button', { name: 'Değerlendirme dosyasını indir', exact: true }).click()
    const download = await event; const file = path.join(out, 'review-packet.json'); await download.saveAs(file)
    const packet = JSON.parse(fs.readFileSync(file, 'utf8')); assert.deepEqual(packet.analysis.result.payment_review, value)
    await page.getByRole('button', { name: 'Bu sonucu değerlendir', exact: true }).click()
    await page.getByRole('heading', { name: 'İnsan değerlendirmesi', exact: true }).waitFor()
    await page.locator('summary').filter({ hasText: 'Özgün otomatik sonuç, mevzuat gerekçesi ve model kapsamı' }).click()
    assert.ok((await page.locator('body').innerText()).includes('Kontrol dışındaki hareketlerin mutabakatı doğrulanmadı'))
    await page.setViewportSize({ width: 390, height: 844 }); assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false)
    await page.screenshot({ path: path.join(out, 'mobile-scope.png'), fullPage: true })

    const listing = await (await page.request.get(base + '/api/operator/cases')).json()
    const old = listing.items.find(c => c.snapshot_sha256 === original.case.snapshot_sha256); assert.ok(old)
    const before = await (await page.request.get(base + '/api/operator/cases/' + old.id)).json()
    assert.deepEqual(before.snapshot, original.case.snapshot)
    await page.goto(base + '/dosyalar/' + old.id)
    await page.getByTestId('payment-results').waitFor()
    assert.equal(await page.getByTestId('legacy-state-origin').count(), 0, '1.9.2 already required explicit user states')
    await page.getByRole('link', { name: 'Kayıtları yeniden incele', exact: true }).click()
    const reanalysis = page.waitForResponse(r => r.url().endsWith('/api/operator/payments/review') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'Ödeme mutabakatını incele', exact: true }).click()
    const current = await (await reanalysis).json()
    assert.ok(current.payment_review.checks.find(c => c.control === 'shared_reference').observation.includes('bu kontrolün dışında'))
    const after = await (await page.request.get(base + '/api/operator/cases/' + old.id)).json(); assert.deepEqual(after.snapshot, before.snapshot)
    assert.deepEqual(errors, [])
    fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify({ passed: true, cases: results,
      corrected_scope_visible_in_result_report_and_review: true, saved_snapshot_and_packet_preserved: true,
      old_snapshot_unchanged_on_explicit_reanalysis: true, no_false_default_state_notice_for_v192: true,
      duplicate_cash_not_inferred_from_reference: true, source_promotion_allowed: false,
      mobile_no_overflow: true, real_model_calls: 0, page_errors: errors }, null, 2))
    console.log('PASS: reference scope, report/review packet, explicit old reanalysis and mobile')
  } catch (e) {
    fs.writeFileSync(path.join(out, 'failure.txt'), String(e) + '\n' + await page.locator('body').innerText())
    await page.screenshot({ path: path.join(out, 'failure.png'), fullPage: true }); throw e
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
