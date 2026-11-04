// Real Edge, import, control engine, bounded renderer and one local style call.
// Artificial responses are used only to test corrupt and stale boundaries.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const ts = require('typescript')
const base = (process.argv[2] || 'http://127.0.0.1:8775').replace(/\/$/, '')
async function main() {
  const out = path.resolve(__dirname, '../../output/playwright/procurement-grounding')
  fs.mkdirSync(out, { recursive: true })
  const bundle = ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src/lib/procurement-grounding.ts'), 'utf8'),
    { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS } }).outputText
  const mod = { exports: {} }; new Function('module', 'exports', bundle)(mod, mod.exports)
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', acceptDownloads: true })
  const page = await context.newPage(); page.setDefaultTimeout(45000)
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  const posts = []; page.on('request', r => { if (r.method() === 'POST' && r.url().includes('/api/procurement-grounding/explain')) posts.push(r.postDataJSON()) })
  try {
    const input = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../../docs/benchmarks/procurement_grounding_v1/inputs.json'), 'utf8')).find(i => i.variant === 'approval_missing').input
    await page.goto(`${base}/satin-alma-inceleme`)
    await page.getByRole('heading', { name: 'Satın alma incelemesi', exact: true }).waitFor()
    assert.equal(posts.length, 0)
    const imported = page.waitForResponse(r => r.url().includes('/import-preview') && r.request().method() === 'POST')
    await page.locator('input[type=file]').setInputFiles({ name: 'onay-eksik.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(input)) })
    assert.equal((await imported).status(), 200)
    const reviewed = page.waitForResponse(r => r.url().endsWith('/api/procurement-legal/review') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).click()
    const ordinary = await (await reviewed).json()
    await page.getByTestId('procurement-results').waitFor()
    const panel = page.getByTestId('grounded-explanation')
    await panel.locator('summary').click()
    assert.equal(posts.length, 0)
    const run = panel.getByRole('button', { name: 'Kanıta bağlı açıklamayı hazırla', exact: true })
    const explanation = page.waitForResponse(r => r.url().endsWith('/api/procurement-grounding/explain'))
    await run.click(); const explained = await explanation; assert.equal(explained.status(), 200)
    const value = await explained.json()
    await panel.getByTestId('grounded-claims').waitFor()
    assert.equal(value.attempts, 0); assert.equal(posts[0].input.provider, 'template')
    await panel.getByText(/Onay referansı aktarımda bulunmuyor; piyasa araştırması referansı mevcut/).waitFor()
    assert(mod.exports.isGroundedExplanation(value, ordinary))
    const mutations = [v => { v.legal_validation = true }, v => { v.analysis_sha256 = '0'.repeat(64) },
      v => { v.claims[0].dimension = 'money' }, v => { v.claims[0].source_ids = ['TR-5018-33'] }, v => { v.claims = [] },
      v => { v.claims[0].document_states[0].research_reference = 'missing_reference'; v.packet.entries[0].document_states[0].research_reference = 'missing_reference' }]
    for (const mutate of mutations) { const corrupt = structuredClone(value); mutate(corrupt); assert.equal(mod.exports.isGroundedExplanation(corrupt, ordinary), false) }
    const downloadEvent = page.waitForEvent('download'); await panel.getByRole('button', { name: 'Kanıtlı açıklamayı indir' }).click()
    const download = await downloadEvent; await download.saveAs(path.join(out, 'explanation.json'))
    assert.equal(JSON.parse(fs.readFileSync(path.join(out, 'explanation.json'), 'utf8')).analysis_sha256, ordinary.analysis_sha256)
    // One explicit real model call, after the frozen research run finished.
    await panel.getByLabel('Sunumu yerel model seçsin').check()
    const selected = page.waitForResponse(r => r.url().endsWith('/api/procurement-grounding/explain'), { timeout: 150000 })
    await run.click(); const styled = await (await selected).json()
    assert.equal(styled.attempts, 1); assert.equal(styled.mode, 'evidence_llm_style')
    assert.equal(styled.semantic_validation, false); assert.equal(styled.legal_validation, false)
    await panel.getByText(/Sunumu yerel model seçti/).waitFor()
    await panel.scrollIntoViewIfNeeded(); await panel.screenshot({ path: path.join(out, 'evidence-desktop.png') })
    await page.route('**/api/procurement-grounding/explain', async route => {
      const corrupt = structuredClone(value); corrupt.analysis_sha256 = '0'.repeat(64)
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(corrupt) })
    })
    await run.click(); await panel.getByRole('alert').filter({ hasText: /eşleşmedi/ }).waitFor()
    assert.equal(await panel.getByTestId('grounded-claims').count(), 0)
    await page.unroute('**/api/procurement-grounding/explain')
    await page.goto(`${base}/proje-ozeti`)
    const study = page.getByTestId('grounding-study')
    await study.getByText('43 / 46', { exact: true }).waitFor()
    await study.getByText('37 / 46', { exact: true }).waitFor()
    const response = await context.request.get(`${base}/api/procurement-grounding/study`)
    assert.equal(response.status(), 200); const summary = await response.json()
    assert(mod.exports.isGroundingStudy(summary))
    for (const mutate of [v => { v.expert_validated = true }, v => { v.primary.mean_difference = .5 }, v => { v.unique_requests++ }]) {
      const corrupt = structuredClone(summary); mutate(corrupt); assert.equal(mod.exports.isGroundingStudy(corrupt), false)
    }
    const noteEvent = page.waitForEvent('download'); await page.getByRole('button', { name: 'Proje özetini indir', exact: true }).click()
    await (await noteEvent).saveAs(path.join(out, 'project-note.md'))
    const note = fs.readFileSync(path.join(out, 'project-note.md'), 'utf8')
    assert(note.includes('43/46') && note.includes('37/46') && note.includes('126'))
    await study.scrollIntoViewIfNeeded(); await study.screenshot({ path: path.join(out, 'study-desktop.png') })
    await page.setViewportSize({ width: 390, height: 844 })
    await study.scrollIntoViewIfNeeded(); await study.screenshot({ path: path.join(out, 'study-mobile.png') })
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth+1))
    assert.deepEqual(errors, [])
    fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify({ passed: true, guard_checks: 11,
      real_style_calls: 1, no_automatic_model_calls: true, stale_response_rejected: true,
      imported_real_api: true, download_verified: true, mobile_no_page_overflow: true }, null, 2))
    console.log('Grounded explanation: real import/review/template/local style, guards, downloads, mobile passed')
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
