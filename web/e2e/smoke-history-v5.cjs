const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const zlib = require('node:zlib')
const { chromium } = require('playwright-core')
const base = process.argv[2] || 'http://127.0.0.1:8784'
const out = process.env.PROCUREMENT_E2E_OUTPUT || path.resolve(__dirname, '../../output/goal-continuation/v6-history-browser')
const backup = path.resolve(__dirname, '../../output/goal-continuation/actual-v5-packaged-backup.json.gz')

async function main() {
  fs.mkdirSync(out, { recursive: true })
  const rows = JSON.parse(zlib.gunzipSync(fs.readFileSync(backup))).cases.map(row => row.case)
  const old = rows.find(row => {
    const result = JSON.parse(row.snapshot).result
    return result.version === 'procurement_legal_v5' && result.findings.some(f => f.control === 'payment_repeat')
  })
  assert.ok(old)
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  page.setDefaultTimeout(45000)
  const errors=[]; page.on('pageerror', error => errors.push(error.message))
  try {
    const before = await (await page.request.get(base+'/api/operator/cases?limit=100')).json()
    const existing = new Set(before.items.map(row => row.id))
    const added = rows.filter(row => !existing.has(row.id)).length
    assert.ok(added > 0, 'Use a store that has not already restored this V5 backup')
    await page.goto(base+'/yardim')
    await page.getByLabel('İnceleme yedeği', { exact: true }).setInputFiles(backup)
    await page.getByRole('button', { name: added+' yeni incelemeyi ekle', exact: true }).click()
    await page.getByRole('status').filter({ hasText: /eklendi/ }).waitFor()
    const after = await (await page.request.get(base+'/api/operator/cases?limit=100')).json()
    assert.equal(after.total, before.total+added)
    await page.goto(base+'/dosyalar/'+old.id)
    await page.getByRole('heading', { name: old.title, exact: true }).waitFor()
    await page.getByText('Kaynak veya uygulama sürümü değişti', { exact: false }).waitFor()
    const saved = await (await page.request.get(base+'/api/operator/cases/'+old.id)).json()
    assert.equal(saved.current_compatible, false)
    assert.equal(saved.snapshot_sha256, old.snapshot_sha256)
    await page.screenshot({ path: path.join(out,'v5-archived-record.png'), fullPage: true })
    const popup = page.waitForEvent('popup')
    await page.getByRole('link', { name: 'Yazdır / PDF kaydet', exact: true }).click()
    const report = await popup; await report.waitForLoadState()
    await report.getByText('Arşiv incelemesi:', { exact: false }).waitFor()
    assert.equal((await report.locator('body').textContent()).includes('m.71/2(a)'), false)
    await report.close()
    await page.getByRole('link', { name: 'Kayıtları yeniden incele', exact: true }).click()
    const run = page.getByRole('button', { name: 'İncelemeyi başlat', exact: true })
    const [response] = await Promise.all([
      page.waitForResponse(r => r.url().endsWith('/api/procurement-legal/review') && r.request().method()==='POST', { timeout: 180000 }),
      run.click(),
    ])
    assert.equal(response.status(),200)
    const current = await response.json()
    assert.equal(current.version,'procurement_legal_v6')
    assert.ok(current.sources.some(source => source.id==='TR-5018-71'))
    assert.equal((await (await page.request.get(base+'/api/operator/cases/'+old.id)).json()).snapshot_sha256,old.snapshot_sha256)
    assert.deepEqual(errors,[])
    fs.writeFileSync(path.join(out,'result.json'),JSON.stringify({passed:true,source_app_version:'1.5.0',mixed_v4_v5_backup:true,
      added,old_snapshot_unchanged:true,old_report_no_m71:true,current_reanalysis_v6:true,
      reanalysis_model_posts:current.legal_reasoning.attempts,page_errors:errors},null,2))
    console.log('PASS: actual packaged 1.5.0 mixed backup restored, V5 rendered/reported with own law, V6 reanalysis preserves old snapshot.')
  } catch(error) {
    fs.writeFileSync(path.join(out,'failure.txt'),String(error)+'\n'+await page.locator('body').innerText())
    await page.screenshot({path:path.join(out,'failure.png'),fullPage:true})
    throw error
  } finally {await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1})
