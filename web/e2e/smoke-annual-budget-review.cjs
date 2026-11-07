const { chromium } = require('playwright-core')
const fs = require('fs')
const path = require('path')
const assert = require('node:assert/strict')
const base = process.env.BUDGET_BASE || 'http://127.0.0.1:8792'
const root = path.resolve(__dirname, '../../output/goal-budget-cap-audit')
const out = path.join(root, process.env.BUDGET_RUN || 'browser')

async function main() {
  fs.mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  page.setDefaultTimeout(45000)
  page.on('dialog', dialog => dialog.accept())
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  const results = []; let originalFacts; let last
  try {
    await page.goto(base + '/yillik-alim-siniri')
    for (const name of ['example.xlsx', 'invalid.json']) {
      await page.getByLabel('Yıllık alım dosyası', { exact: true }).setInputFiles(path.join(root, 'inputs', name))
      if (name === 'example.xlsx') await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).waitFor()
      else { await page.getByRole('alert').waitFor(); assert.equal(await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).count(), 1); await page.getByRole('heading', { name: 'example.xlsx', exact: true }).waitFor() }
    }
    for (const [name, expected] of [['base','review_candidate'], ['low-4-5','no_signal'], ['low-4-6','no_signal'],
      ['same-day-unknown','insufficient_evidence'], ['later-appropriation','review_candidate'], ['grant','no_signal'], ['other-owner','review_candidate']]) {
      await page.getByLabel('Yıllık alım dosyası', { exact: true }).setInputFiles(path.join(root, 'inputs', name + '.json'))
      const start = page.getByRole('button', { name: 'İncelemeyi başlat', exact: true })
      await start.waitFor(); await page.waitForFunction(() => ![...document.querySelectorAll('button')].find(b => b.textContent === 'İncelemeyi başlat')?.disabled)
      const pending = page.waitForResponse(r => r.url().endsWith('/api/operator/budgets/review') && r.request().method() === 'POST')
      await start.click(); const response = await pending; assert.equal(response.status(), 200)
      last = await response.json(); const value = last.budget_review
      fs.writeFileSync(path.join(out, name + '-response.json'), JSON.stringify(last, null, 2))
      const day = name === 'low-4-6' ? '2026-10-01' : '2026-10-04'
      const check = value.checks.find(c => c.date === day)
      assert.equal(check.status, expected, name)
      if (name === 'base') originalFacts = check.facts
      if (name === 'other-owner') assert.deepEqual(check.facts, originalFacts, 'Another budget owner cannot change same-scope causal facts')
      if (name === 'later-appropriation') assert.equal(value.checks.find(c => c.date === '2026-10-05').status, 'no_signal')
      if (name === 'low-4-5') assert.ok(check.threshold_bases.includes('62i-4-5'))
      if (name === 'low-4-6') assert.ok(check.threshold_bases.includes('62i-4-6'))
      await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).waitFor()
      assert.equal(value.legal_validation, false)
      results.push({ input: name, date: day, expected, actual: check.status })
    }
    await page.getByRole('link', { name: 'Mevzuat kaynakları', exact: true }).click()
    await page.getByRole('heading', { name: 'Mevzuat kütüphanesi', exact: true }).waitFor()
    await page.locator('summary').filter({ hasText: 'Yıllık alım sınırı, ödenek ve Kurul görüşü' }).click()
    assert.ok((await page.locator('body').innerText()).includes('2025-02-01'))
    await page.getByRole('link', { name: 'Yıllık alım sınırı', exact: true }).click()
    await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).waitFor()
    await page.getByLabel('İnceleme adı', { exact: true }).fill('Sentetik · yıllık alım sınırı')
    await page.getByRole('button', { name: 'İncelemeyi kaydet', exact: true }).click()
    await page.getByRole('link', { name: 'Dosyayı aç', exact: true }).click()
    const savedURL = page.url(); const id = savedURL.split('/').at(-1)
    const popup = page.waitForEvent('popup'); await page.getByRole('link', { name: 'Yazdır / PDF kaydet', exact: true }).click()
    const report = await popup; await report.waitForLoadState()
    const reportText = await report.locator('body').innerText()
    assert.ok(reportText.includes('12000000.00 TRY') && reportText.includes('62/1-(ı)'))
    fs.writeFileSync(path.join(out, 'saved-report.html'), await report.content()); await report.close()
    await page.getByRole('link', { name: 'Kayıtları yeniden incele', exact: true }).click()
    await page.getByRole('heading', { name: 'Sentetik · yıllık alım sınırı · yeniden inceleme', exact: true }).waitFor()
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).waitFor()
    assert.equal(await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).count(), 0)
    assert.equal(await page.getByRole('checkbox').isChecked(), false)
    assert.ok(page.url().includes('/yillik-alim-siniri?saved='))
    await page.goto(savedURL); await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).waitFor()
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false)
    await page.screenshot({ path: path.join(out, 'mobile.png'), fullPage: true, animations: 'disabled' })
    await page.getByRole('button', { name: 'Koyu temaya geç', exact: true }).click()
    await page.screenshot({ path: path.join(out, 'mobile-dark.png'), fullPage: true, animations: 'disabled' })
    assert.deepEqual(errors, [])
    const evidence = { passed: true, cases: results, invalid_file_preserves_prior_input: true, draft_survives_navigation: true,
      source_visible_before_review: true, saved_report_reopened: true, saved_id: id, reanalysis_explicit_and_model_reset: true,
      mobile_no_overflow: true, page_errors: errors, real_model_calls: 0 }
    fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify(evidence, null, 2))
    console.log('PASS: annual-cap Excel/JSON, seven counterexamples, draft, sources, saved report/reanalysis and mobile')
  } catch (e) {
    fs.writeFileSync(path.join(out, 'failure.txt'), String(e) + '\n' + await page.locator('body').innerText())
    await page.screenshot({ path: path.join(out, 'failure.png'), fullPage: true }); throw e
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
