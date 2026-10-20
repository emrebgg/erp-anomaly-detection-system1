const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8000').replace(/\/$/, '')

async function main() {
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
  const errors = [], writes = []
  await context.route('**/*', route => {
    if (route.request().method() !== 'GET') { writes.push(route.request().method()); return route.abort() }
    return route.continue()
  })
  const page = await context.newPage()
  page.setDefaultTimeout(120000)
  page.on('pageerror', e => errors.push(e.message))
  const out = path.resolve(__dirname, '../../outputs/playwright/joint-finance-v2')
  fs.mkdirSync(out, { recursive: true })
  try {
    const response = await context.request.get(`${base}/api/research/joint-finance-v2`, { timeout: 120000 })
    assert.equal(response.status(), 200)
    const report = await response.json(), model = report.models.joint_catboost
    assert.equal(report.version, 'joint_finance_v2')
    assert.equal(report.features.length, 232)
    assert.equal(report.cohorts.length, 6)
    assert.ok(report.cohorts.every(c => c.methods.joint_catboost.model_sha256 === model.model_sha256 &&
      c.methods.joint_catboost.threshold === model.threshold && c.methods.joint_catboost.abstained_cases === 0))
    await page.goto(`${base}/karsilastirmalar`)
    const table = page.getByRole('table', { name: 'V2 aynı testte model karşılaştırması', exact: true })
    await table.waitFor()
    assert.equal(await table.locator('tbody tr').count(), 6)
    await table.screenshot({ path: path.join(out, 'same-fresh-tests.png') })
    const filters = page.getByLabel('V2 vaka filtreleri', { exact: true })
    for (const [key, label] of [['lost_tp', 'Kaybedilen tespitler'], ['new_fp', 'Ek yanlış alarmlar'], ['removed_fp', 'Azalan yanlış alarmlar'], ['all', 'Tüm kayıtlar']]) {
      const ready = page.waitForResponse(r => r.url().includes(`/joint-finance-v2/cases?cohort=synb2b_2026102131&outcome=${key}&`) && r.status() === 200)
      await filters.getByRole('button', { name: label, exact: true }).click()
      const rows = await (await ready).json()
      assert.equal(rows.filter, key)
      assert.equal(rows.model_sha256, model.model_sha256)
    }
    for (const cohort of ['synb2b_2026102131', 'finrca_2026102121']) {
      if (cohort.startsWith('finrca')) {
        const ready = page.waitForResponse(r => r.url().includes(`/joint-finance-v2/cases?cohort=${cohort}&`) && r.status() === 200)
        await page.getByLabel('V2 inceleme grubu').selectOption(cohort)
        await ready
        const all = page.waitForResponse(r => r.url().includes(`/joint-finance-v2/cases?cohort=${cohort}&outcome=all&`) && r.status() === 200)
        await filters.getByRole('button', { name: 'Tüm kayıtlar', exact: true }).click()
        await all
      }
      const queue = page.getByRole('table', { name: 'V2 vaka incelemesi', exact: true })
      const ready = page.waitForResponse(r => r.url().includes(`/joint-finance-v2/explanation/${cohort}/`) && r.status() === 200)
      await queue.getByRole('button', { name: /V2 açıklaması/ }).first().click()
      const reason = await (await ready).json()
      assert.equal(reason.features.length, 232)
      assert.ok(reason.additivity_error < 1e-7)
      assert.equal(reason.model_sha256, model.model_sha256)
      assert.equal(reason.threshold, model.threshold)
      assert.ok(reason.source_records.length > 0)
      if (cohort.startsWith('finrca')) assert.ok(reason.features.filter(f => f.feature.startsWith('context__')).every(f => f.value === null))
      else assert.ok(reason.features.some(f => f.feature.startsWith('context__') && f.value !== null))
      const panel = page.getByLabel('V2 işlem açıklaması', { exact: true })
      await panel.getByText('Kaynak kayıtları göster', { exact: true }).click()
      await panel.screenshot({ path: path.join(out, `${cohort}-explanation.png`) })
    }
    await page.setViewportSize({ width: 390, height: 844 })
    await table.scrollIntoViewIfNeeded()
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2))
    await page.screenshot({ path: path.join(out, 'mobile.png') })
    await context.route('**/api/research/joint-finance-v2', async route => {
      const tampered = structuredClone(report)
      tampered.cohorts[0].methods.joint_catboost.model_sha256 = 'incorrect'
      await route.fulfill({ contentType: 'application/json', body: JSON.stringify(tampered) })
    })
    await page.reload()
    await page.getByText('V2 model kimliği veya deney kapsamı doğrulanamadı. Sonuçlar gösterilmiyor.', { exact: true }).waitFor()
    assert.equal(await table.count(), 0)
    assert.deepEqual(errors, [])
    assert.deepEqual(writes, [])
    console.log(JSON.stringify({ ok: true, actual_edge: true, same_fresh_cohorts: 6, features: 232,
      native_shap_exact: true, gains_and_regressions_visible: true, unknown_fin_context: true,
      mobile_no_overflow: true, wrong_model_fail_closed: true }))
  } finally { await context.close(); await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
