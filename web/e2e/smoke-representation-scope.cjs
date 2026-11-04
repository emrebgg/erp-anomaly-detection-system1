// Real UI/API checks of the narrow 62/i representation exception and old snapshots.
const { chromium } = require('playwright-core')
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const base = process.env.REPRESENTATION_BASE || 'http://127.0.0.1:8792'
const root = path.resolve(__dirname, '../../output/goal-representation-scope')
const out = path.join(root, process.env.REPRESENTATION_RUN || 'development-browser')
const realModel = process.env.REPRESENTATION_MODEL === '1'

async function main() {
  fs.mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  page.setDefaultTimeout(60000); page.on('dialog', d => d.accept())
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  const rows = []; let last
  async function run(name, expected, model = false) {
    await page.goto(base + '/yillik-alim-siniri')
    await page.getByLabel('Yıllık alım dosyası', { exact: true }).setInputFiles(path.join(root, 'inputs', name + '.json'))
    const start = page.getByRole('button', { name: 'İncelemeyi başlat', exact: true })
    await start.waitFor(); await page.waitForFunction(() => ![...document.querySelectorAll('button')].find(b => b.textContent === 'İncelemeyi başlat')?.disabled)
    if (model) await page.getByRole('checkbox').check()
    const pending = page.waitForResponse(r => r.url().endsWith('/api/operator/budgets/review') && r.request().method() === 'POST', { timeout: 210000 })
    await start.click(); const response = await pending; assert.equal(response.status(), 200)
    last = await response.json(); fs.writeFileSync(path.join(out, name + '-response.json'), JSON.stringify(last, null, 2))
    assert.equal(last.budget_review.checks.at(-1).status, expected, name)
    await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).waitFor()
    rows.push({ name, status: expected, mode: last.budget_review.mode })
    return last
  }
  try {
    if (!realModel) {
      for (const [name, expected] of [['unknown','insufficient_evidence'], ['accommodation','no_signal'], ['travel','no_signal'],
        ['subsistence','no_signal'], ['missing-reference','insufficient_evidence'], ['21f','review_candidate'],
        ['ordinary','review_candidate'], ['other','review_candidate']]) await run(name, expected)
    } else {
      await run('model-other', 'review_candidate', true)
      assert.equal(last.budget_review.mode, 'llm_selection', 'Requires an actual successful model response')
      assert.equal(last.budget_review.generation.model_findings, 1)
      assert.equal(last.budget_review.attempts, 1)
      assert.ok(last.budget_review.entries[0].selection.argument_ids.length > 0)
    }
    const value = last.budget_review
    await page.getByLabel('İnceleme adı', { exact: true }).fill('Sentetik · temsil istisnası ' + (realModel ? 'gerçek model' : 'karşı örnek'))
    await page.getByRole('button', { name: 'İncelemeyi kaydet', exact: true }).click()
    await page.getByRole('link', { name: 'Dosyayı aç', exact: true }).click()
    const savedURL = page.url(); const id = savedURL.split('/').at(-1)
    const savedResponse = await page.request.get(base + '/api/operator/cases/' + id)
    const saved = await savedResponse.json()
    assert.deepEqual(saved.snapshot.result.budget_review, value)
    fs.writeFileSync(path.join(out, 'saved-case.json'), JSON.stringify(saved, null, 2))
    const popup = page.waitForEvent('popup'); await page.getByRole('link', { name: 'Yazdır / PDF kaydet', exact: true }).click()
    const report = await popup; await report.waitForLoadState()
    assert.ok((await report.locator('body').innerText()).includes('22/d temsil/ağırlama kayıtlarının sınıflaması'))
    fs.writeFileSync(path.join(out, 'report.html'), await report.content()); await report.close()
    await page.locator('summary').filter({ hasText: 'İnsan değerlendirmesi için dosya hazırla' }).click()
    await page.getByLabel('Değerlendirme dosyasının içeriği', { exact: true }).selectOption('reasoning_review')
    const event = page.waitForEvent('download'); await page.getByRole('button', { name: 'Değerlendirme dosyasını indir', exact: true }).click()
    const download = await event; const packetFile = path.join(out, 'review-packet.json'); await download.saveAs(packetFile)
    const packet = JSON.parse(fs.readFileSync(packetFile, 'utf8'))
    assert.deepEqual(packet.analysis.result.budget_review, value)
    await page.getByRole('button', { name: 'Bu sonucu değerlendir', exact: true }).click()
    await page.getByRole('heading', { name: 'İnsan değerlendirmesi', exact: true }).waitFor()
    await page.locator('summary').filter({ hasText: 'Özgün otomatik sonuç, mevzuat gerekçesi ve model kapsamı' }).click()
    assert.ok((await page.locator('body').innerText()).includes('Diğer tür beyanı'))
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false)
    await page.screenshot({ path: path.join(out, 'mobile-review.png'), fullPage: true })
    if (!realModel) {
      const old = JSON.parse(fs.readFileSync(path.join(root, 'original-v190-representation-case.json'), 'utf8'))
      const listing = await (await page.request.get(base + '/api/operator/cases')).json()
      const original = listing.items.find(c => c.snapshot_sha256 === old.snapshot_sha256)
      assert.ok(original, 'Original sealed-engine fixture must be restored to the isolated store')
      const loadedOld = await (await page.request.get(base + '/api/operator/cases/' + original.id)).json()
      assert.deepEqual(loadedOld.snapshot, old.snapshot)
      await page.goto(base + '/dosyalar/' + original.id)
      await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).waitFor()
      assert.ok((await page.locator('body').innerText()).includes('Kaynak veya uygulama sürümü değişti'))
      await page.getByRole('link', { name: 'Kayıtları yeniden incele', exact: true }).click()
      assert.equal(await page.getByRole('checkbox').isChecked(), false)
      const pending = page.waitForResponse(r => r.url().endsWith('/api/operator/budgets/review') && r.request().method() === 'POST')
      await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).click()
      const reanalysis = await (await pending).json()
      assert.equal(reanalysis.budget_review.checks.at(-1).status, 'insufficient_evidence')
      fs.writeFileSync(path.join(out, 'old-case-reanalysis.json'), JSON.stringify(reanalysis, null, 2))
    }
    assert.deepEqual(errors, [])
    fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify({ passed: true, cases: rows,
      real_model_calls: realModel ? value.attempts : 0, generation: value.generation,
      saved_url: savedURL, report_and_review_packet_preserved: true, mobile_no_overflow: true,
      old_snapshot_reanalysis_explicit: !realModel, legal_validation: false, semantic_validation: false, page_errors: errors }, null, 2))
    console.log('PASS: narrow representation exception; saved report/review packet' + (realModel ? '; actual model 1/1' : '; eight counterexamples and original archive reanalysis'))
  } catch (e) {
    fs.writeFileSync(path.join(out, 'failure.txt'), String(e) + '\n' + await page.locator('body').innerText())
    await page.screenshot({ path: path.join(out, 'failure.png'), fullPage: true }); throw e
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
