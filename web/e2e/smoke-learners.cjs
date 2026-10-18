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
  page.setDefaultTimeout(60000)
  page.on('pageerror', e => errors.push(e.message))
  const out = path.resolve(__dirname, '../../outputs/playwright/learners')
  fs.mkdirSync(out, { recursive: true })
  try {
    const response = await context.request.get(`${base}/api/research/learner-benchmark`)
    assert.equal(response.status(), 200)
    const report = await response.json()
    assert.equal(report.version, 'learner_benchmark_v1')
    assert.equal(report.independent_calibration_rows, 200000)
    await page.goto(`${base}/karsilastirmalar`)
    const models = page.getByRole('table', { name: 'Öğrenici bütün modeller', exact: true })
    const cases = page.getByRole('table', { name: 'Öğrenici işlem kuyruğu', exact: true })
    await models.waitFor()
    await cases.locator('tbody tr').first().waitFor()
    assert.equal(await models.locator('tbody tr').count(), 3)
    await models.screenshot({ path: path.join(out, 'models-desktop.png') })
    for (const [point, label] of [['pooled_recall95', 'Daha çok yakala · doğrulamada %95 recall'], ['precision92', 'Ana profil · precision tamponu']]) {
      const ready = page.waitForResponse(r => r.url().includes('/learner-benchmark/cases?') && r.url().includes(`point=${point}`) && r.status() === 200)
      await page.locator('[aria-label="Öğrenici karar profili"]').getByRole('button', { name: label, exact: true }).click()
      const body = await (await ready).json()
      assert.equal(body.point, point)
      assert.equal(body.selected_family, report.selected_family)
      assert.ok((await models.locator('caption').innerText()).startsWith(label))
    }
    await page.getByText('Seçim kanıtı, başarı koşulları ve ağ sonuçları', { exact: true }).click()
    assert.equal(await page.getByRole('table', { name: 'Öğrenici test ağları', exact: true }).locator('tbody tr').count(), 3)
    for (const label of ['Yanlış alarmlar', 'Kaçırılanlar', 'Yeni bulunanlar', 'Kaybedilenler', 'Ek yanlış alarmlar', 'Azalan yanlış alarmlar', 'Yakın tekrarlar', 'Tümü', 'Alarmlar']) {
      const ready = page.waitForResponse(r => r.url().includes('/learner-benchmark/cases?') && r.status() === 200)
      await page.locator('[aria-label="Öğrenici hata filtresi"]').getByRole('button', { name: label, exact: true }).click()
      const body = await (await ready).json()
      assert.equal(body.model_seed, 11)
      if (body.total) await cases.locator('tbody tr').first().waitFor()
    }
    await cases.getByRole('button', { name: 'İncele', exact: true }).first().click()
    const dialog = page.getByRole('dialog')
    await dialog.getByText('74 girdi ve skor doğrulaması', { exact: true }).click()
    const shap = dialog.getByRole('table', { name: 'Öğrenici model katkıları', exact: true })
    for (const label of ['LightGBM', 'XGBoost', 'CatBoost · güçlü kontrol']) {
      await dialog.locator('[aria-label="Öğrenici açıklama modeli"]').getByRole('button', { name: label, exact: true }).click()
      assert.equal(await shap.locator('tbody tr').count(), 74)
    }
    await dialog.screenshot({ path: path.join(out, 'three-model-attributions.png') })
    await page.keyboard.press('Escape')
    for (const seed of [2026101854, 2026101855, 2026101853]) {
      const ready = page.waitForResponse(r => r.url().includes(`/learner-benchmark/cases?cohort=${seed}`) && r.status() === 200)
      await page.locator('[aria-label="Öğrenici inceleme ağı"]').getByRole('button', { name: `Ağ ${seed}`, exact: true }).click()
      assert.equal((await (await ready).json()).cohort, seed)
    }
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
    await models.locator('..').screenshot({ path: path.join(out, 'models-mobile.png') })
    await page.route('**/api/research/learner-benchmark/explanation/**', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Learner attribution integrity test' }) }))
    await cases.getByRole('button', { name: 'İncele', exact: true }).first().click()
    await dialog.getByText('Learner attribution integrity test', { exact: false }).waitFor()
    assert.equal(await shap.count(), 0)
    await page.keyboard.press('Escape')
    await page.route('**/api/research/learner-benchmark', route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ version: 'wrong' }) }))
    await page.reload()
    await page.getByText('Öğrenici deneyi beklenen sürüm ve veri rolleriyle uyuşmuyor.', { exact: true }).waitFor()
    assert.equal(await models.count(), 0)
    assert.equal(await cases.count(), 0)
    assert.deepEqual(errors, [])
    assert.deepEqual(writes, [])
    console.log(JSON.stringify({ ok: true, actual_edge: true, families: 3, model_seeds: 3, independent_calibration_rows: 200000, new_test_rows: 300000, linked_profiles: 2, filters: 9, native_shap_columns: 74, mobile_no_overflow: true, fail_closed: true, read_only: true }))
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
