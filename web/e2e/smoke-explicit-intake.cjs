const { chromium } = require('playwright-core')
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const base = process.env.INTAKE_BASE || 'http://127.0.0.1:8792'
const root = path.resolve(__dirname, '../../output/goal-explicit-state-audit')
const out = path.join(root, process.env.INTAKE_RUN || 'development-browser')

async function main() {
  fs.mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  page.setDefaultTimeout(60000); page.on('dialog', d => d.accept())
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  const checks = []
  const get = async url => { const r = await page.request.get(base + url); assert.equal(r.status(), 200); return r.json() }
  const file = (name, value) => { const p = path.join(out, name); fs.writeFileSync(p, JSON.stringify(value, null, 2)); return p }
  async function rejectUpload(label, name, data, suffix, expectedText) {
    const pending = page.waitForResponse(r => r.url().endsWith(suffix) && r.request().method() === 'POST')
    await page.getByLabel(label, { exact: true }).setInputFiles(file(name, data))
    const r = await pending; assert.equal(r.status(), 422)
    await page.getByRole('alert').waitFor()
    assert.ok((await page.getByRole('alert').innerText()).includes(expectedText))
    checks.push({ input: name, status: 422, missing_state_rejected: true })
  }
  async function saveResult(name) {
    await page.getByLabel('İnceleme adı', { exact: true }).fill(name)
    await page.getByRole('button', { name: 'İncelemeyi kaydet', exact: true }).click()
    await page.getByRole('link', { name: 'Dosyayı aç', exact: true }).click()
    await page.getByRole('heading', { name, exact: true }).waitFor()
    assert.equal(await page.getByTestId('legacy-state-origin').count(), 0)
    const saved = await get('/api/operator/cases/' + page.url().split('/').at(-1))
    file(name.includes('sözleşme') ? 'new-contract-case.json' : 'new-payment-case.json', saved)
    return saved
  }
  try {
    const contract = await get('/api/operator/contracts/example')
    await page.goto(base + '/sozlesme-inceleme')
    await page.getByRole('button', { name: 'Sözleşme örneğiyle dene', exact: true }).click()
    await page.getByLabel('Sözleşme kimliği', { exact: true }).waitFor()
    const badContract = structuredClone(contract); delete badContract.contracts[0].increases[1].status
    await rejectUpload('Sözleşme aktarım dosyası', 'missing-increase-status.json', badContract, '/api/operator/contracts/import-preview', 'satır 2')
    assert.equal(await page.getByLabel('Sözleşme kimliği', { exact: true }).inputValue(), contract.contracts[0].id)
    const contractResponse = page.waitForResponse(r => r.url().endsWith('/api/operator/contracts/review') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'Sözleşmeyi incele', exact: true }).click()
    const value = await (await contractResponse).json()
    assert.equal(value.contract_review.mode, 'template')
    assert.equal(value.contract_review.checks.find(c => c.control === 'increase_limit').status, 'review_candidate')
    await saveResult('Sentetik sözleşme · açık durumlar')

    const payment = await get('/api/operator/payments/example')
    await page.goto(base + '/odeme-mutabakat')
    await page.getByRole('button', { name: 'Tutar farkı örneği', exact: true }).click()
    await page.waitForFunction(() => [...document.querySelectorAll('input')].some(i => i.value === 'BANKA-01'))
    const badPayment = structuredClone(payment); delete badPayment.bank_transactions[0].status
    await rejectUpload('Ödeme mutabakat aktarım dosyası', 'missing-bank-status.json', badPayment, '/api/operator/payments/import-preview', 'Banka hareketleri')
    const standard = (await get('/api/procurement-legal/examples')).items.find(e => e.id === 'line_consistent').payload
    delete standard.invoice_lines[0].kind
    await rejectUpload('Ödeme mutabakat aktarım dosyası', 'missing-standard-line-kind.json', standard, '/api/operator/payments/import-preview', 'Fatura kalemleri')
    assert.ok(await page.locator('input').evaluateAll(nodes => nodes.some(n => n.value === 'BANKA-01')))
    const paymentResponse = page.waitForResponse(r => r.url().endsWith('/api/operator/payments/review') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'Ödeme mutabakatını incele', exact: true }).click()
    const reconciliation = await (await paymentResponse).json()
    assert.equal(reconciliation.payment_review.mode, 'template')
    const saved = await saveResult('Sentetik ödeme · açık durumlar')
    assert.equal(saved.snapshot.result.payment_review.input.bank_transactions[0].status, 'posted')

    const fixture = JSON.parse(fs.readFileSync(path.join(root, 'original-v191-contract.json'), 'utf8')).case
    const listing = await get('/api/operator/cases')
    const old = listing.items.find(c => c.snapshot_sha256 === fixture.snapshot_sha256); assert.ok(old)
    await page.goto(base + '/dosyalar/' + old.id)
    await page.getByTestId('legacy-state-origin').waitFor()
    const restored = await get('/api/operator/cases/' + old.id); assert.deepEqual(restored.snapshot, fixture.snapshot)
    const popup = page.waitForEvent('popup'); await page.getByRole('link', { name: 'Yazdır / PDF kaydet', exact: true }).click()
    const report = await popup; await report.waitForLoadState()
    assert.ok((await report.locator('body').innerText()).includes('otomatik doldurulabiliyordu'))
    fs.writeFileSync(path.join(out, 'old-report.html'), await report.content()); await report.close()
    await page.locator('summary').filter({ hasText: 'İnsan değerlendirmesi için dosya hazırla' }).click()
    const downloadEvent = page.waitForEvent('download'); await page.getByRole('button', { name: 'Değerlendirme dosyasını indir', exact: true }).click()
    const download = await downloadEvent; await download.saveAs(path.join(out, 'old-records-only.json'))
    await page.getByRole('button', { name: 'Bu sonucu değerlendir', exact: true }).click()
    await page.getByRole('heading', { name: 'İnsan değerlendirmesi', exact: true }).waitFor()
    await page.locator('summary').filter({ hasText: 'Özgün kayıtlar ve kurum kapsamı' }).click()
    await page.getByTestId('legacy-state-origin').waitFor()
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false)
    await page.screenshot({ path: path.join(out, 'mobile-state-origin.png'), fullPage: true })
    assert.deepEqual(errors, [])
    file('result.json', { passed: true, rejected_uploads: checks, known_draft_retained_after_error: true,
      explicit_contract_and_payment_review_saved: true, old_snapshot_unchanged: true,
      old_state_origin_limit_visible_in_case_report_and_review: true, no_false_notice_for_new_cases: true,
      mobile_no_overflow: true, real_model_calls: 0, page_errors: errors })
    console.log('PASS: explicit-state intake, three missing-state uploads, retained drafts, valid reviews and legacy provenance')
  } catch (e) {
    fs.writeFileSync(path.join(out, 'failure.txt'), String(e) + '\n' + await page.locator('body').innerText())
    await page.screenshot({ path: path.join(out, 'failure.png'), fullPage: true }); throw e
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
