// Final packaged application, synthetic inputs; no model call in this UI flow.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const base = process.argv[2] || 'http://127.0.0.1:8791'
const root = path.resolve(__dirname, '../../output/goal-relationship-audit')
const out = process.env.PROCUREMENT_E2E_OUTPUT || path.join(root, 'packaged-buyer-browser')

async function main() {
  fs.mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  page.setDefaultTimeout(45000)
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  const results = []; let originalFacts
  try {
    for (const [name, expected] of [['base', 'review_candidate'], ['same-buyer', 'insufficient_evidence'],
      ['unknown-buyer', 'insufficient_evidence'], ['no-shortage', 'no_signal'], ['other-buyer', 'review_candidate']]) {
      await page.goto(base + '/satin-alma-inceleme')
      await page.getByLabel('ERP aktarım dosyası', { exact: true }).setInputFiles(path.join(root, 'inputs', name + '.json'))
      const start = page.getByRole('button', { name: 'İncelemeyi başlat', exact: true })
      await start.waitFor(); await page.waitForFunction(() => ![...document.querySelectorAll('button')].find(b => b.textContent === 'İncelemeyi başlat')?.disabled)
      const pending = page.waitForResponse(r => r.url().endsWith('/api/procurement-legal/review') && r.request().method() === 'POST')
      await start.click(); const response = await pending; assert.equal(response.status(), 200)
      const result = await response.json()
      fs.writeFileSync(path.join(out, name + '-response.json'), JSON.stringify(result, null, 2))
      const control = result.controls.find(c => c.id === 'line_acceptance')
      assert.equal(control.status, expected)
      const finding = result.findings.find(f => f.control === 'line_acceptance')
      if (expected === 'review_candidate') {
        const facts = finding.fact_ids.map(id => result.facts.find(f => f.id === id)).map(({ label, value, evidence_ids }) => ({ label, value, evidence_ids }))
        if (name === 'base') originalFacts = facts
        else assert.deepEqual(facts, originalFacts, 'Another buyer must not alter the primary factual evidence')
        const entry = result.legal_reasoning.entries.find(e => e.finding_id === finding.id)
        assert.equal(entry.state, 'conditional_concern')
        assert.equal(finding.legal_verdict, 'not_determined')
        assert.ok(entry.arguments.some(a => a.source_id === 'TR-GOODS-ACCEPTANCE'))
        assert.ok(entry.arguments.some(a => a.source_id === 'TR-5018-33'))
        for (const id of facts.flatMap(f => f.evidence_ids)) {
          assert.ok(!['other-invoice', 'other-payment'].includes(result.evidence.find(e => e.id === id).record.id))
        }
      }
      results.push({ input: name, expected, actual: control.status })
    }
    await page.getByRole('button').filter({ hasText: 'Kesin ödenen kalemlerin kabul miktarı' }).click()
    await page.getByRole('tab', { name: 'Mevzuat', exact: true }).click()
    await page.screenshot({ path: path.join(out, 'conditional-sources.png'), fullPage: true })
    await page.getByLabel('İnceleme adı', { exact: true }).fill('Sentetik · kurumlar arası referans ayrımı')
    await page.getByRole('button', { name: 'İncelemeyi kaydet', exact: true }).click()
    await page.getByRole('link', { name: 'Dosyayı aç', exact: true }).click()
    const popup = page.waitForEvent('popup')
    await page.getByRole('link', { name: 'Yazdır / PDF kaydet', exact: true }).click()
    const report = await popup; await report.waitForLoadState()
    const reportText = await report.locator('body').innerText()
    assert.ok(reportText.includes('12 adet') && reportText.includes('10 adet'))
    assert.ok(reportText.includes('5018') && reportText.includes('Mal Alımları'))
    fs.writeFileSync(path.join(out, 'current-report.html'), await report.content())
    await report.close()
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false)
    await page.screenshot({ path: path.join(out, 'mobile.png'), fullPage: true })
    const old = JSON.parse(fs.readFileSync(path.join(root, 'actual-v6-restore.json'), 'utf8')).checks.find(c => c.has_batch_metadata)
    assert.ok(old)
    await page.goto(base + '/dosyalar/' + old.id)
    const oldPopup = page.waitForEvent('popup')
    await page.getByRole('link', { name: 'Yazdır / PDF kaydet', exact: true }).click()
    const oldReport = await oldPopup; await oldReport.waitForLoadState()
    assert.ok((await oldReport.locator('body').innerText()).includes('Arşiv incelemesi'))
    await oldReport.close()
    assert.deepEqual(errors, [])
    fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify({ passed: true, cases: results,
      matching_invoice_payment_amounts: true, unrelated_evidence_excluded: true, conditional_sources_visible: true,
      saved_and_printed: true, archived_batch_report_opened: true, real_model_calls: 0, mobile_no_overflow: true, page_errors: errors }, null, 2))
    console.log('PASS: five buyer/reference counterexamples, conditional sources, save/report, archived batch report and mobile')
  } catch (e) {
    fs.writeFileSync(path.join(out, 'failure.txt'), String(e) + '\n' + await page.locator('body').innerText())
    await page.screenshot({ path: path.join(out, 'failure.png'), fullPage: true }); throw e
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
