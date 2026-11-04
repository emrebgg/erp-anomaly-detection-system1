// Real Edge, live API, real compiled TypeScript guard; no model calls here.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const ts = require('typescript')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8775').replace(/\/$/, '')
const output = path.resolve(__dirname, '../../output/playwright/procurement-study')

async function main() {
  fs.mkdirSync(output, { recursive: true })
  const response = await fetch(`${base}/api/procurement-legal/study`)
  assert.equal(response.status, 200); const report = await response.json()
  const module = { exports: {} }
  const compiled = ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src/lib/procurement-study.ts'), 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText
  new Function('module', 'exports', compiled)(module, module.exports)
  const { isProcurementStudy } = module.exports
  assert.ok(isProcurementStudy(report))
  let guardChecks = 1
  for (const change of [
    r => { r.expert_validated = true }, r => { r.legal_accuracy = 1 },
    r => { r.operational.confusion.review_candidate.no_signal++ },
    r => { r.llm.accepted = r.llm.attempts+1 }, r => { r.families[1].id = r.families[0].id },
    r => { r.operational.abstained = 0 }, r => { r.registry_sha256 = 'invalid' },
    r => { r.families.pop() }, r => { r.llm.attempts++ },
    r => { r.performance.median_ms = -1 }, r => { r.llm.expert_scored = true },
  ]) { const bad = structuredClone(report); change(bad); assert.equal(isProcurementStudy(bad), false); guardChecks++ }
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1050 }, locale: 'tr-TR' })
  const page = await context.newPage(); page.setDefaultTimeout(45000)
  const errors = []; let reviewRequests = 0
  page.on('pageerror', e => errors.push(e.message))
  page.on('request', r => { if (r.url().endsWith('/api/procurement-legal/review')) reviewRequests++ })
  try {
    await page.goto(`${base}/proje-ozeti`)
    const panel = page.getByTestId('procurement-study-results'); await panel.waitFor()
    assert.ok((await panel.innerText()).includes('720/720'))
    assert.ok((await page.getByTestId('procurement-study-llm').innerText()).includes('11 gerçek çağrı'))
    assert.equal(await panel.locator('tbody tr').count(), 10)
    for (const [label, expectedKind] of [['Veri seti', 'developer_synthetic_stress'], ['Ayrı cevap anahtarı', 'developer_answer_key'], ['Kontrol raporu', 'developer_synthetic_stress'], ['LLM deneyi ve boş uzman alanları', 'developer_synthetic_stress']]) {
      const waiting = page.waitForEvent('download'); await panel.getByRole('link', { name: label, exact: true }).click()
      const file = await waiting; const target = path.join(output, file.suggestedFilename()); await file.saveAs(target)
      const data = JSON.parse(fs.readFileSync(target, 'utf8')); assert.equal(data.kind, expectedKind)
      if (label === 'Veri seti') assert.equal(data.items.length, 720)
    }
    const waiting = page.waitForEvent('download'); await page.getByRole('button', { name: 'Proje özetini indir', exact: true }).click()
    const file = await waiting; const target = path.join(output, 'meeting-summary.md'); await file.saveAs(target)
    assert.ok(fs.readFileSync(target, 'utf8').includes('720 vaka, 200 ilişkili grup'))
    await page.getByTestId('procurement-study').screenshot({ path: path.join(output, 'study-desktop.png') })
    await page.setViewportSize({ width: 390, height: 844 })
    await page.getByTestId('procurement-study').scrollIntoViewIfNeeded()
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth+1), false)
    await page.getByTestId('procurement-study').screenshot({ path: path.join(output, 'study-mobile.png') })
    const corrupt = structuredClone(report); corrupt.expert_validated = true
    await page.route('**/api/procurement-legal/study', r => r.fulfill({ json: corrupt }))
    await page.reload(); await page.getByText('Bu sürümle eşleşen deney raporu doğrulanamadı.', { exact: true }).waitFor()
    assert.equal(await page.getByTestId('procurement-study-results').count(), 0)
    assert.deepEqual(errors, []); assert.equal(reviewRequests, 0)
    fs.writeFileSync(path.join(output, 'result.json'), JSON.stringify({ ok: true, guardChecks, errors, reviewRequests, cases: report.cases, actual_llm_calls_in_published_report: report.llm.attempts, legal_accuracy_measured: false }, null, 2))
    console.log('procurement-study: PASS')
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
