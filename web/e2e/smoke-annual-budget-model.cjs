const { chromium } = require('playwright-core')
const fs = require('fs')
const path = require('path')
const assert = require('node:assert/strict')
const base = process.env.BUDGET_BASE || 'http://127.0.0.1:8792'
const root = path.resolve(__dirname, '../../output/goal-budget-cap-audit')
const out = path.join(root, process.env.BUDGET_RUN || 'model-browser')

async function main() {
  fs.mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  page.setDefaultTimeout(45000); page.on('dialog', d => d.accept())
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  try {
    await page.goto(base + '/yillik-alim-siniri')
    await page.getByRole('button', { name: 'Örnekle dene', exact: true }).click()
    await page.getByRole('checkbox').check()
    const pending = page.waitForResponse(r => r.url().endsWith('/api/operator/budgets/review') && r.request().method() === 'POST', { timeout: 210000 })
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).click()
    const response = await pending; assert.equal(response.status(), 200)
    const result = await response.json(); const value = result.budget_review
    fs.writeFileSync(path.join(out, 'response.json'), JSON.stringify(result, null, 2))
    assert.equal(value.mode, 'llm_selection', 'This test requires a successful real local model response')
    assert.equal(value.generation.model_findings, 2); assert.equal(value.attempts, 1)
    await page.getByTestId('generation-summary').waitFor()
    assert.ok((await page.getByTestId('generation-summary').innerText()).includes('2 / 2'))
    assert.ok((await page.locator('body').innerText()).includes('Modelin seçtiği dayanak'))
    await page.getByLabel('İnceleme adı', { exact: true }).fill('Sentetik · gerçek yerel model · yıllık sınır')
    await page.getByRole('button', { name: 'İncelemeyi kaydet', exact: true }).click()
    await page.getByRole('link', { name: 'Dosyayı aç', exact: true }).click()
    await page.getByTestId('generation-summary').waitFor()
    await page.screenshot({ path: path.join(out, 'saved-model.png'), fullPage: true })
    const popup = page.waitForEvent('popup'); await page.getByRole('link', { name: 'Yazdır / PDF kaydet', exact: true }).click()
    const report = await popup; await report.waitForLoadState()
    const text = await report.locator('body').innerText()
    assert.ok(text.includes('2 uygun bulgunun 2 tanesinde') && text.includes('Yerel modelin önceliklendirdiği dayanak'))
    fs.writeFileSync(path.join(out, 'report.html'), await report.content()); await report.close()
    assert.deepEqual(errors, [])
    fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify({ passed: true, real_model_calls: value.attempts,
      model_digest: value.generation.batches[0].telemetry.model_digest, eligible: 2, selected: 2,
      source_ids: [...new Set(value.entries.flatMap(e => e.selection.argument_ids.map(id => e.arguments.find(a => a.id === id).source_id)))],
      saved_url: page.url(), report_scope_preserved: true, legal_validation: false, semantic_validation: false, page_errors: errors }, null, 2))
    console.log('PASS: actual local model, selected official basis, saved/reopened result and report scope')
  } catch (e) {
    fs.writeFileSync(path.join(out, 'failure.txt'), String(e)+'\n'+await page.locator('body').innerText())
    await page.screenshot({ path: path.join(out, 'failure.png'), fullPage: true }); throw e
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
