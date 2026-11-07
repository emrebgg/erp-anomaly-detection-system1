// Real local API + Edge, isolated store, no model generation. SPA navigation
// keeps the same in-memory workspace, as normal in-app saved-case links do.
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8796').replace(/\/$/, '')
const out = path.resolve(process.argv[3] || 'output/playwright/delivery-1203/budget-preservation')
async function main() {
  fs.mkdirSync(out, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  page.setDefaultTimeout(45000)
  const errors = [], dialogs = [], modelRequests = []; let accept = true
  page.on('pageerror', e => errors.push(e.message))
  page.on('dialog', async d => { dialogs.push(d.message()); await (accept ? d.accept() : d.dismiss()) })
  page.on('request', r => { if (r.method() === 'POST' && /\/(?:model|rag|process-rag)-rationales$/.test(new URL(r.url()).pathname)) modelRequests.push(r.url()) })
  const responseTo = suffix => page.waitForResponse(r => r.url().endsWith(suffix))
  const ready = () => page.waitForFunction(() => [...document.querySelectorAll('button')].some(b => b.textContent === 'İncelemeyi başlat' && !b.matches(':disabled')))
  async function exported() {
    const pending = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Bu kayıtları JSON indir', exact: true }).click()
    const file = await (await pending).path(); return JSON.parse(fs.readFileSync(file, 'utf8'))
  }
  async function review() {
    const pending = responseTo('/api/operator/budgets/review')
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).click()
    const r = await pending; assert.equal(r.status(), 200); const value = await r.json()
    assert.equal(value.budget_review.attempts, 0)
    await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).waitFor(); return value
  }
  async function pick(input, status) {
    const pending = responseTo('/api/operator/budgets/import-preview')
    await page.getByLabel('Yıllık alım dosyası', { exact: true }).setInputFiles(input)
    const r = await pending; assert.equal(r.status(), status); const value = await r.json(); await ready(); return value
  }
  async function navigateSaved(id) {
    await page.evaluate(target => { history.pushState({}, '', target); dispatchEvent(new PopStateEvent('popstate')) }, '/yillik-alim-siniri?saved=' + id)
  }
  async function back() { await page.getByRole('link', { name: 'Yıllık alım sınırı', exact: true }).click(); await ready() }
  async function assertPreserved(input) {
    await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).waitFor()
    assert.deepEqual(await exported(), input)
  }
  try {
    const health = await (await page.request.get(base + '/api/operator/health')).json()
    assert.ok(path.resolve(health.storage_path).toLowerCase().startsWith((path.resolve(__dirname, '../../output/tests') + path.sep).toLowerCase()), 'Use only an isolated output/tests store')
    await page.goto(base + '/yillik-alim-siniri')
    await page.getByRole('button', { name: 'Örnekle dene', exact: true }).click(); await ready()
    const originalInput = await exported(); let original = await review()
    let release
    const gate = new Promise(resolve => { release = resolve })
    await page.route('**/api/operator/budgets/import-preview', async route => { await gate; await route.continue() })
    const pendingInvalid = responseTo('/api/operator/budgets/import-preview')
    await page.getByLabel('Yıllık alım dosyası', { exact: true }).setInputFiles({ name: 'broken.json', mimeType: 'application/json', buffer: Buffer.from('{"format":"broken"}') })
    try {
      await page.getByText('Yeni kayıtlar doğrulanıyor.', { exact: false }).waitFor()
      assert.equal(await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).isDisabled(), true)
      assert.equal(await page.getByTestId('model-rationale-panel').count(), 0)
      await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).waitFor()
    } finally { release() }
    assert.equal((await pendingInvalid).status(), 422); await page.unroute('**/api/operator/budgets/import-preview'); await ready()
    await page.getByRole('alert').waitFor(); assert.equal(dialogs.length, 0); await assertPreserved(originalInput)
    const replacement = structuredClone(originalInput); replacement.context.scope_reference = 'TEST replacement should require confirmation'
    const file = { name: 'replacement.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(replacement)) }
    accept = false; await pick(file, 200); assert.equal(dialogs.length, 1); await assertPreserved(originalInput)
    const example = responseTo('/api/operator/budgets/example'); await page.getByRole('button', { name: 'Örnekle dene', exact: true }).click(); assert.equal((await example).status(), 200); await ready()
    assert.equal(dialogs.length, 2); await assertPreserved(originalInput)
    accept = true; const applied = await pick(file, 200)
    assert.deepEqual(await exported(), applied.input); await page.getByRole('heading', { name: 'replacement.json', exact: true }).waitFor()
    assert.equal(await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).count(), 0)
    await page.getByRole('button', { name: 'Örnekle dene', exact: true }).click(); await ready(); original = await review()
    const stableInput = await exported()
    await navigateSaved('not-a-case'); await page.getByRole('alert').filter({ hasText: 'Kayıt kimliği okunamadı' }).waitFor(); await assertPreserved(stableInput); await back()
    await navigateSaved('00000000-0000-0000-0000-000000000000'); await page.getByRole('alert').waitFor(); await ready(); await assertPreserved(stableInput); await back()
    const examples = await (await page.request.get(base + '/api/procurement-legal/examples')).json()
    const main = examples.items.find(e => e.id === 'approval_sequence').payload
    const otherReview = await page.request.post(base + '/api/procurement-legal/review', { data: main }); assert.equal(otherReview.status(), 200)
    const other = await otherReview.json()
    const wrongSaved = await page.request.post(base + '/api/operator/cases', { data: { session_id: other.review_session_id, expected_analysis_sha256: other.analysis_sha256, title: 'TEST non-budget case' } }); assert.equal(wrongSaved.status(), 200)
    await navigateSaved((await wrongSaved.json()).case.id); await page.getByRole('alert').filter({ hasText: 'yıllık ödenek incelemesi içermiyor' }).waitFor(); await ready(); await assertPreserved(stableInput); await back()
    const savedResponse = await page.request.post(base + '/api/operator/cases', { data: { session_id: original.review_session_id, expected_analysis_sha256: original.analysis_sha256, expected_budget_sha256: original.budget_review.review_sha256, title: 'TEST budget preservation saved fixture' } }); assert.equal(savedResponse.status(), 200)
    const saved = (await savedResponse.json()).case
    accept = false; await navigateSaved(saved.id); await page.getByText('Yeni kayıtlar uygulanmadı.', { exact: false }).waitFor(); await ready(); await assertPreserved(stableInput); await back()
    accept = true; await navigateSaved(saved.id); await page.getByRole('heading', { name: saved.title + ' · yeniden inceleme', exact: true }).waitFor(); await ready()
    assert.equal(await page.getByRole('heading', { name: 'Yıllık alım sınırı sonuçları', exact: true }).count(), 0)
    assert.equal(await page.getByLabel('Yerel model mevzuat dayanağını ve belge önceliğini seçsin', { exact: true }).isChecked(), false)
    const unchanged = await (await page.request.get(base + '/api/operator/cases/' + saved.id)).json(); assert.deepEqual(unchanged.snapshot, saved.snapshot)
    await page.setViewportSize({ width: 390, height: 844 }); assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))
    await page.screenshot({ path: path.join(out, 'mobile.png'), fullPage: true })
    assert.deepEqual(errors, []); assert.deepEqual(modelRequests, [])
    const summary = { passed: true, app_version: health.version, invalid_import_keeps_input_and_result: true, pending_import_readonly: true, replacement_and_example_cancel_preserve_work: true, valid_replacement_applied_after_confirmation: true, malformed_missing_and_wrong_type_saved_links_preserve_draft: true, saved_link_cancel_preserves_work: true, valid_saved_link_requires_reanalysis: true, saved_snapshot_unchanged: true, mobile_no_overflow: true, model_generation_requests: 0, synthetic: true }
    fs.writeFileSync(path.join(out, 'summary.json'), JSON.stringify(summary, null, 2)); console.log(JSON.stringify(summary))
  } catch (e) { fs.writeFileSync(path.join(out, 'failure.txt'), String(e) + '\n' + await page.locator('body').innerText()); await page.screenshot({ path: path.join(out, 'failure.png'), fullPage: true }); throw e }
  finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
