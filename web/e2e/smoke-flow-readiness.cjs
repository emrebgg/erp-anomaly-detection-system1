// Setup messages and partial-work visibility; no LLM generation.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {chromium}=require('playwright-core')
const base=(process.argv[2]||'http://127.0.0.1:8797').replace(/\/$/,'')
const fixture=process.argv[3]
async function main(){
  assert.ok(fixture,'Pass an accepted full-upload saved-case.json')
  const saved=JSON.parse(fs.readFileSync(path.resolve(fixture),'utf8'))
  const output=path.resolve(__dirname,'../../output/playwright/flow-readiness/run-'+Date.now());fs.mkdirSync(output,{recursive:true})
  const browser=await chromium.launch({channel:'msedge',headless:true}),page=await browser.newPage({viewport:{width:1440,height:1000},locale:'tr-TR'})
  page.setDefaultTimeout(60000);page.on('dialog',d=>d.accept());const errors=[],generations=[]
  page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.method()==='POST'&&/\/(?:process-)?rag-rationales$/.test(r.url()))generations.push(r.url())})
  try{
    const metadata={version:'procurement_local_model_status_v1',provider:'ollama',model:'gemma4:12b-it-q4_K_M',state:'service_unavailable',calls_llm:false,verification_scope:'installed_model_metadata',checked_at:new Date().toISOString(),model_digest:null}
    await page.route('**/api/operator/model-status',route=>route.fulfill({json:metadata}))
    await page.goto(base+'/satin-alma-inceleme')
    const model=page.getByTestId('local-model-status');await model.getByText('Model hizmetine erişilemiyor.',{exact:false}).waitFor()
    assert.ok((await model.innerText()).includes('Ollama uygulamasını açın'))
    await page.screenshot({path:path.join(output,'unavailable-message.png')})
    await page.unroute('**/api/operator/model-status')
    await model.getByRole('button',{name:'Model durumunu yenile',exact:true}).click();await model.getByText('Yerel model bulundu',{exact:false}).waitFor()
    const upload=page.waitForResponse(r=>r.url().endsWith('/api/procurement-legal/import-preview')&&r.request().method()==='POST')
    await page.getByLabel('ERP aktarım dosyası',{exact:true}).setInputFiles(path.resolve(__dirname,'../../output/tests/full-flow-upload-fixtures/current.json'))
    assert.equal((await upload).status(),200)
    await page.getByTestId('import-preview').waitFor();await page.getByRole('button',{name:'İncelemeyi başlat',exact:true}).click()
    const progress=page.getByTestId('review-progress');await progress.getByText('Süreç incelemesi henüz çalıştırılmadı.',{exact:false}).waitFor()
    assert.ok((await progress.innerText()).includes('0 / 3 bulguda'))
    const pending=page.waitForResponse(r=>r.url().endsWith('/api/operator/process-review')&&r.request().method()==='POST')
    await page.getByTestId('process-review-panel').getByRole('button',{name:'Süreç ve modeli incele',exact:true}).click();assert.equal((await pending).status(),200)
    await progress.getByText('Geçmiş eklenmedi; ML çalıştırılmadı.',{exact:false}).waitFor()
    await page.goto(base+'/dosyalar/'+saved.id)
    await page.getByTestId('process-rag-output').waitFor();const stored=page.getByTestId('review-progress')
    assert.ok((await stored.innerText()).includes('4 / 7 bulguda'))
    assert.ok((await stored.innerText()).includes('2 kaynaklı, 2 yalnız olgusal'))
    assert.ok((await stored.innerText()).includes('Görüntülenen sonuç kaydedildi.'))
    const report=await page.request.get(base+'/api/operator/cases/'+saved.id+'/report');assert.equal(report.status(),200)
    const html=await report.text();assert.ok(html.includes('4 / 7 bulguda')&&html.includes('3 bulguda henüz yok'))
    await page.setViewportSize({width:390,height:844});await stored.scrollIntoViewIfNeeded()
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await page.screenshot({path:path.join(output,'progress-mobile.png')})
    assert.deepEqual(generations,[]);assert.deepEqual(errors,[])
    const summary={passed:true,service_unavailable_message:true,live_model_metadata_available:true,unrun_process_visible:true,no_history_ml_visible:true,
      saved_coverage:{drafted:4,total:7,source_grounded:2,factual_only:2},report_coverage:true,mobile_no_overflow:true,model_generation_requests:0,output}
    fs.writeFileSync(path.join(output,'summary.json'),JSON.stringify(summary,null,2));console.log(JSON.stringify(summary))
  }catch(error){fs.writeFileSync(path.join(output,'failure.txt'),String(error)+'\n'+await page.locator('body').innerText());await page.screenshot({path:path.join(output,'failure.png')});throw error}
  finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
