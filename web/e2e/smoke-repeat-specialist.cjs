// Real Edge and live verified API; corrupted fixtures exercise rejection only.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const ts = require('typescript')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8775').replace(/\/$/, '')
async function main() {
  const output = path.resolve(__dirname, '../../output/playwright/repeat-specialist'); fs.mkdirSync(output, { recursive: true })
  const response = await fetch(`${base}/api/repeat-specialist/summary`); assert.equal(response.status, 200); const data = await response.json()
  const module = { exports: {} }
  const compiled = ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src/lib/repeat-specialist.ts'), 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText
  new Function('module', 'exports', compiled)(module, module.exports)
  const { isRepeatSpecialist } = module.exports; assert.ok(isRepeatSpecialist(data)); let guardChecks = 1
  for (const change of [
    r => { r.expert_validated = true }, r => { r.acceptance.production_promoted = true },
    r => { r.unique_test_rows = 750000 }, r => { r.acceptance.met = true },
    r => { r.profiles.binary_catboost.average_precision = 1 }, r => { r.new_feasible_models = 3 },
    r => { r.budgets.multiclass_catboost[0].precision = 1 }, r => { r.profiles.binary_catboost.feasible_runs = 1 },
    r => { r.contrasts.catboost.average_precision.low = 2 }, r => { r.legal_validation = true },
  ]) { const corrupt = structuredClone(data); change(corrupt); assert.equal(isRepeatSpecialist(corrupt), false); guardChecks++ }
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  const page = await context.newPage(); page.setDefaultTimeout(45000); const errors = []; const forbidden = []
  page.on('pageerror', e => errors.push(e.message)); page.on('request', r => { if (r.method() === 'POST' && /review|train|predict/.test(r.url())) forbidden.push(r.url()) })
  try {
    await page.goto(`${base}/proje-ozeti`); const panel = page.getByTestId('repeat-specialist-results'); await panel.waitFor()
    const text = await panel.innerText()
    for (const expected of ['250.000', '0/6', '77,44', '78,14', '-0,70', '+2,98', '29,92', 'terfi yapılmadı']) assert.ok(text.includes(expected), expected)
    assert.equal(await panel.locator('tbody tr').count(), 5)
    const waiting = page.waitForEvent('download'); await page.getByRole('link', { name: 'Model raporunu indir', exact: true }).click()
    const download = await waiting; const file = path.join(output, download.suggestedFilename()); await download.saveAs(file)
    const report = JSON.parse(fs.readFileSync(file, 'utf8')); assert.equal(report.unique_test_rows, 250000); assert.equal(report.acceptance.met, false)
    await page.getByTestId('repeat-specialist-study').screenshot({ path: path.join(output, 'desktop.png') })
    const summaryWait = page.waitForEvent('download'); await page.getByRole('button', { name: 'Proje özetini indir', exact: true }).click()
    const summary = await summaryWait; const target = path.join(output, 'project-summary.md'); await summary.saveAs(target)
    assert.ok(fs.readFileSync(target, 'utf8').includes('Mükerrer fatura uzman modeli karşılaştırması'))
    await page.setViewportSize({ width: 390, height: 844 }); await page.getByTestId('repeat-specialist-study').scrollIntoViewIfNeeded()
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth+1), false)
    await page.getByTestId('repeat-specialist-study').screenshot({ path: path.join(output, 'mobile.png') })
    const corrupt = structuredClone(data); corrupt.expert_validated = true
    await page.route('**/api/repeat-specialist/summary', r => r.fulfill({ json: corrupt }))
    await page.reload(); await page.getByText('Bu sürümle eşleşen model deney raporu doğrulanamadı.', { exact: true }).waitFor()
    assert.equal(await page.getByTestId('repeat-specialist-results').count(), 0)
    assert.deepEqual(errors, []); assert.deepEqual(forbidden, [])
    fs.writeFileSync(path.join(output, 'result.json'), JSON.stringify({ passed: true, real_api: true, guardChecks, errors, model_calls: 0, review_calls: 0, horizontal_overflow: false, acceptance_failed_preserved: true, training_seeds_not_counted_as_new_records: true }, null, 2))
    console.log('repeat-specialist: PASS')
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
