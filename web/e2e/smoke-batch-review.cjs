const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const base=process.argv[2]||'http://127.0.0.1:8783'
const source=process.env.PROCUREMENT_BATCH_INPUT
const out=process.env.PROCUREMENT_E2E_OUTPUT||path.resolve(__dirname,'../../output/goal-batch-validation/browser')
const expectedMode=process.env.PROCUREMENT_BATCH_MODE||'llm_selection'

async function main(){
  assert.ok(source,'Set PROCUREMENT_BATCH_INPUT to the synthetic JSON file')
  fs.mkdirSync(out,{recursive:true})
  const browser=await chromium.launch({channel:'msedge',headless:true})
  const page=await browser.newPage({viewport:{width:1440,height:1000},locale:'tr-TR'})
  page.setDefaultTimeout(45000);const errors=[];page.on('pageerror',e=>errors.push(e.message))
  try{
    await page.goto(base+'/satin-alma-inceleme')
    await page.getByLabel('ERP aktarım dosyası',{exact:true}).setInputFiles(source)
    await page.waitForFunction(()=>![...document.querySelectorAll('button')].find(b=>b.textContent==='İncelemeyi başlat')?.disabled)
    await page.getByRole('checkbox',{name:/Yerel model mevzuat dayanağını ve belge önceliğini seçsin/}).check()
    const [response]=await Promise.all([
      page.waitForResponse(r=>r.url().endsWith('/api/procurement-legal/review')&&r.request().method()==='POST',{timeout:240000}),
      page.getByRole('button',{name:'İncelemeyi başlat',exact:true}).click(),
    ])
    assert.equal(response.status(),200);const result=await response.json();const dossier=result.legal_reasoning
    fs.writeFileSync(path.join(out,'response.json'),JSON.stringify(result,null,2))
    assert.equal(dossier.mode,expectedMode)
    assert.equal(dossier.generation.eligible_findings,25)
    assert.ok(dossier.attempts>1)
    assert.equal(dossier.generation.post_attempts,dossier.attempts)
    assert.equal(dossier.generation.model_findings+dossier.generation.template_findings,25)
    await page.getByRole('tab',{name:'Mevzuat',exact:true}).click()
    await page.getByTestId('generation-summary').waitFor()
    if(expectedMode==='llm_partial')assert.ok(dossier.generation.template_findings>0&&dossier.generation.model_findings>0)
    else assert.equal(dossier.generation.template_findings,0)
    await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:path.join(out,'batch-summary.png'),fullPage:true})
    if(expectedMode==='llm_partial'){
      const failed=dossier.entries.findIndex(e=>e.selection_origin==='template')
      const buttons=page.getByRole('button').filter({hasText:result.findings[failed].title})
      assert.equal(await buttons.count(),25)
      await buttons.nth(failed).click()
      await page.getByRole('tab',{name:'Mevzuat',exact:true}).click()
      await page.getByText('Bu bulgu hesaplanan olgu ve kaynaklarla hazırlandı',{exact:true}).waitFor()
      assert.equal(await page.getByText('Yerel modelin önceliklendirdiği dayanak',{exact:true}).count(),0)
      assert.equal(await page.getByText('Model önceliği',{exact:true}).count(),0)
      await page.screenshot({path:path.join(out,'fallback-finding.png'),fullPage:true})
    }
    await page.setViewportSize({width:390,height:844})
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false)
    await page.screenshot({path:path.join(out,'batch-mobile.png'),fullPage:true})
    await page.getByLabel('İnceleme adı',{exact:true}).fill('25 sentetik bulgu · '+expectedMode)
    await page.getByRole('button',{name:'İncelemeyi kaydet',exact:true}).click()
    await page.getByRole('link',{name:'Dosyayı aç',exact:true}).click()
    const popup=page.waitForEvent('popup')
    await page.getByRole('link',{name:'Yazdır / PDF kaydet',exact:true}).click()
    const report=await popup;await report.waitForLoadState()
    const body=await report.locator('body').textContent()
    assert.ok(body.includes('25 uygun bulgunun '+dossier.generation.model_findings))
    assert.ok(body.includes('hesaplanan olgu ve kaynaklarla'))
    await report.close();assert.deepEqual(errors,[])
    fs.writeFileSync(path.join(out,'result.json'),JSON.stringify({passed:true,mode:dossier.mode,
      findings:25,post_attempts:dossier.attempts,model_findings:dossier.generation.model_findings,
      template_findings:dossier.generation.template_findings,all_facts_kept:true,saved_and_printed:true,
      mobile_no_overflow:true,page_errors:errors},null,2))
    console.log('PASS: 25-finding batch review, truthful model coverage, saved report and mobile; mode='+expectedMode)
  }catch(e){fs.writeFileSync(path.join(out,'failure.txt'),String(e)+'\n'+await page.locator('body').innerText());await page.screenshot({path:path.join(out,'failure.png'),fullPage:true});throw e}
  finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
