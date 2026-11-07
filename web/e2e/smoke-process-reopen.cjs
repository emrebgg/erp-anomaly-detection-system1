// Recalculate saved inputs; never copy model output or call a provider.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {chromium}=require('playwright-core')
const base=(process.argv[2]||'http://127.0.0.1:8797').replace(/\/$/,''),file=path.resolve(process.argv[3])
async function main(){
  const saved=JSON.parse(fs.readFileSync(file,'utf8')),options=saved.snapshot.result.process_review.input
  const output=path.resolve(__dirname,'../../output/playwright/process-reopen/run-'+Date.now());fs.mkdirSync(output,{recursive:true})
  const browser=await chromium.launch({channel:'msedge',headless:true}),page=await browser.newPage({locale:'tr-TR'})
  page.setDefaultTimeout(60000);page.on('dialog',d=>d.accept());const generations=[],errors=[]
  page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.method()==='POST'&&/\/(?:process-)?rag-rationales$/.test(r.url()))generations.push(r.url())})
  const response=suffix=>page.waitForResponse(r=>r.url().endsWith(suffix)&&r.request().method()==='POST')
  async function mainReview(){const p=response('/api/procurement-legal/review');await page.getByRole('button',{name:'İncelemeyi başlat',exact:true}).click();const r=await p;assert.equal(r.status(),200);await page.getByTestId('process-review-panel').waitFor();return r.json()}
  async function checkOptions(expected){
    const panel=page.getByTestId('process-review-panel')
    for(const [key,label] of [['order_before_invoice','Sipariş, fatura girişinden önce bekleniyor'],['acceptance_before_settlement','Kesin ödemeden önce kabul bekleniyor'],['invoice_before_settlement','Kesin ödemeden önce fatura bekleniyor']])assert.equal(await panel.getByLabel(label,{exact:true}).isChecked(),expected[key])
    if(expected.reference){assert.equal(await panel.getByLabel('Kalibrasyon başlangıcı',{exact:true}).inputValue(),expected.calibration_start);assert.ok((await panel.innerText()).includes(expected.reference.orders.length+' sipariş'))}
    else assert.equal(await panel.getByLabel('Kalibrasyon başlangıcı',{exact:true}).count(),0)
  }
  try{
    const health=await (await page.request.get(base+'/api/operator/health')).json()
    assert.ok(path.resolve(health.storage_path).toLowerCase().startsWith((path.resolve(__dirname,'../../output/tests')+path.sep).toLowerCase()))
    await page.goto(base+'/dosyalar/'+saved.id);await page.getByRole('link',{name:'Kayıtları yeniden incele',exact:true}).click()
    let result=await mainReview();assert.equal(result.process_review,undefined);assert.equal(result.rag_rationales,undefined);assert.equal(result.process_rag_rationales,undefined)
    await checkOptions(options)
    const p=response('/api/operator/process-review');await page.getByTestId('process-review-panel').getByRole('button',{name:'Süreç ve modeli incele',exact:true}).click();const r=await p;assert.equal(r.status(),200,await r.text());result=await r.json()
    assert.deepEqual(result.process_review,saved.snapshot.result.process_review)
    assert.equal(result.rag_rationales,undefined);assert.equal(result.process_rag_rationales,undefined)
    await page.getByRole('button',{name:'Verileri düzenle',exact:true}).click();await mainReview();await checkOptions(options)
    await page.getByRole('button',{name:'Yeni inceleme',exact:true}).click()
    assert.equal(await page.getByLabel('Çalışma örneği',{exact:true}).inputValue(),'local-empty')
    assert.equal(await page.getByRole('button',{name:'İncelemeyi başlat',exact:true}).isDisabled(),true)
    const upload=response('/api/procurement-legal/import-preview');await page.getByLabel('ERP aktarım dosyası',{exact:true}).setInputFiles(path.resolve(__dirname,'../../output/tests/full-flow-upload-fixtures/current.xlsx'));assert.equal((await upload).status(),200)
    await page.getByTestId('import-preview').waitFor();await mainReview()
    await checkOptions({reference:null,order_before_invoice:false,acceptance_before_settlement:false,invoice_before_settlement:false})
    const unchanged=await (await page.request.get(base+'/api/operator/cases/'+saved.id)).json();assert.deepEqual(unchanged.snapshot,saved.snapshot)
    assert.deepEqual(generations,[]);assert.deepEqual(errors,[])
    const summary={passed:true,history_and_cutoff_preserved:true,workflow_flags_preserved:true,process_recalculated_identically:true,old_drafts_not_copied:true,new_review_empty:true,new_upload_clears_history:true,old_snapshot_unchanged:true,model_calls:0,output}
    fs.writeFileSync(path.join(output,'summary.json'),JSON.stringify(summary,null,2));console.log(JSON.stringify(summary))
  }catch(e){fs.writeFileSync(path.join(output,'failure.txt'),String(e)+'\n'+await page.locator('body').innerText());await page.screenshot({path:path.join(output,'failure.png')});throw e}
  finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
