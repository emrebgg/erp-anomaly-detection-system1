// Fictional uploaded records exercise user_supplied transport, not real accuracy.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {chromium}=require('playwright-core')
const base=(process.argv[2]||'http://127.0.0.1:8797').replace(/\/$/,''),restoreBase=(process.argv[3]||'http://127.0.0.1:8798').replace(/\/$/,'')
const fixtures=path.resolve(process.argv[4]||path.join(__dirname,'../../output/tests/full-flow-upload-fixtures'))
const memorySaver=process.env.PROCUREMENT_E2E_PROFILE==='memory_saver'
const providerFixture=process.env.PROCUREMENT_E2E_PROVIDER==='fixture'
async function main(){
  const output=path.resolve(process.argv[5]||path.join(__dirname,'../../output/playwright/full-upload/run-'+Date.now()));fs.mkdirSync(output,{recursive:true})
  const browser=await chromium.launch({channel:'msedge',headless:true}),context=await browser.newContext({viewport:{width:1440,height:1000},locale:'tr-TR'})
  const page=await context.newPage();page.setDefaultTimeout(memorySaver?300000:180000);page.on('dialog',d=>d.accept())
  const errors=[];page.on('pageerror',e=>errors.push(e.message));const modelReceipts=[]
  const write=(name,value)=>fs.writeFileSync(path.join(output,name),JSON.stringify(value,null,2))
  const responseTo=(suffix)=>page.waitForResponse(r=>r.url().endsWith(suffix)&&r.request().method()==='POST')
  async function mainUpload(name,expectedStatus=200){
    const pending=responseTo('/api/procurement-legal/import-preview')
    await page.getByLabel('ERP aktarım dosyası',{exact:true}).setInputFiles(path.join(fixtures,name))
    const r=await pending;assert.equal(r.status(),expectedStatus,await r.text())
    if(expectedStatus===200)await page.getByTestId('import-preview').waitFor();else await page.getByRole('alert').waitFor()
    return r.json()
  }
  async function review(){const pending=responseTo('/api/procurement-legal/review');await page.getByRole('button',{name:'İncelemeyi başlat',exact:true}).click();const r=await pending;assert.equal(r.status(),200,await r.text());const result=await r.json();await page.getByTestId('procurement-results').waitFor();return result}
  async function runProcess(name){
    const panel=page.getByTestId('process-review-panel'),pending=responseTo('/api/procurement-legal/import-preview')
    await panel.getByLabel('Geçmiş satın alma dosyası',{exact:true}).setInputFiles(path.join(fixtures,name))
    assert.equal((await pending).status(),200);await panel.getByText(name,{exact:false}).waitFor()
    await panel.getByLabel('Kalibrasyon başlangıcı',{exact:true}).fill('2025-05-01')
    await panel.getByLabel('Kesin ödemeden önce kabul bekleniyor',{exact:true}).check()
    const run=responseTo('/api/operator/process-review');await panel.getByRole('button',{name:'Süreç ve modeli incele',exact:true}).click()
    const r=await run;assert.equal(r.status(),200,await r.text());const value=await r.json();await panel.getByTestId('process-review-output').waitFor();return value
  }
  try{
    for(const origin of [base,restoreBase]){
      const r=await page.request.get(origin+'/api/operator/health');assert.equal(r.status(),200)
      const health=await r.json(),allowed=path.resolve(__dirname,'../../output/tests')+path.sep
      assert.ok(path.resolve(health.storage_path).toLowerCase().startsWith(allowed.toLowerCase()),'Use only an isolated output/tests store')
    }
    await page.goto(base+'/satin-alma-inceleme')
    assert.equal(await page.getByLabel('Çalışma örneği',{exact:true}).inputValue(),'local-empty')
    assert.equal(await page.getByRole('button',{name:'İncelemeyi başlat',exact:true}).isDisabled(),true)
    await mainUpload('invalid.json',422)
    await mainUpload('current.json');const jsonResult=await review()
    assert.ok(jsonResult.findings.some(f=>f.control==='payment_repeat'&&f.status==='review_candidate'))
    await page.getByRole('button',{name:'Verileri düzenle',exact:true}).click()
    await mainUpload('current.xlsx');let result=await review()
    assert.equal(result.context.data_origin,'user_supplied')
    assert.deepEqual(result.findings.map(f=>[f.control,f.status]),jsonResult.findings.map(f=>[f.control,f.status]))
    assert.equal(await page.getByRole('button',{name:'Bu örneğin geçmişini kullan',exact:true}).count(),0)
    const historyJSON=await runProcess('history.json');result=await runProcess('history.xlsx')
    assert.deepEqual(result.process_review.learning.scores,historyJSON.process_review.learning.scores)
    assert.equal(result.process_review.learning.models[0].train_process_ids.length,30)
    assert.equal(result.process_review.learning.models[0].calibration_process_ids.length,20)
    for(const method of ['Kayıt kuralı','ML modeli','Süreç madenciliği','Süreç kuralı'])assert.ok(await page.getByTestId('finding-list-item').filter({hasText:method}).count(),method)
    const mainPanel=page.getByTestId('rag-rationale-panel')
    if(memorySaver)await mainPanel.getByLabel('RAG açıklamasını düşük bellekle çalıştır',{exact:true}).check()
    let pending,response,attempt
    for(const mainFinding of result.findings){
      await mainPanel.getByLabel('RAG ile açıklanacak bulgu',{exact:true}).selectOption(mainFinding.id)
      const choice=await mainPanel.locator('option').evaluateAll(options=>options.map(o=>o.textContent))
      assert.equal(new Set(choice).size,choice.length,'Findings must be distinguishable before generation')
      if(memorySaver)assert.equal(await mainPanel.getByLabel('RAG açıklamasını düşük bellekle çalıştır',{exact:true}).isChecked(),true,'Keep low-memory choice after each response')
      pending=responseTo('/api/operator/rag-rationales');await mainPanel.getByRole('button',{name:'RAG ile bulguyu açıkla',exact:true}).click()
      response=await pending;assert.equal(response.status(),200,await response.text());result=await response.json()
      attempt=result.rag_rationales.attempts.at(-1);write('main-rag-'+mainFinding.id+'.json',attempt)
      assert.equal(attempt.profile,memorySaver?'memory_saver':'standard')
      assert.equal(attempt.status,'llm_draft',attempt.failure_code);modelReceipts.push({method:'record_rule',finding_id:mainFinding.id,status:attempt.status,attempts:attempt.attempts})
      await mainPanel.getByTestId('rag-rationale-output').waitFor()
    }
    const processPanel=page.getByTestId('process-rag-panel')
    if(memorySaver)await processPanel.getByLabel('Süreç açıklamasını düşük bellekle çalıştır',{exact:true}).check()
    for(const [index,f] of result.process_review.findings.entries()){
      const origin=f.origin;await processPanel.getByLabel('Açıklanacak süreç bulgusu',{exact:true}).selectOption(f.id)
      const choice=await processPanel.locator('option').evaluateAll(options=>options.map(o=>o.textContent))
      assert.equal(new Set(choice).size,choice.length,'Process findings must be distinguishable')
      if(memorySaver)assert.equal(await processPanel.getByLabel('Süreç açıklamasını düşük bellekle çalıştır',{exact:true}).isChecked(),true,'Keep process low-memory choice after each response')
      pending=responseTo('/api/operator/process-rag-rationales');await processPanel.getByRole('button',{name:'Süreç bulgusunu LLM ile açıkla',exact:true}).click()
      response=await pending;assert.equal(response.status(),200,await response.text());result=await response.json()
      attempt=result.process_rag_rationales.attempts.at(-1);write('process-rag-'+index+'-'+origin+'.json',attempt)
      assert.equal(attempt.profile,memorySaver?'memory_saver':'standard')
      assert.equal(attempt.status,'llm_draft',attempt.failure_code);assert.equal(attempt.packet.reasoning_mode,origin==='workflow_rule'?'source_grounded':'evidence_only')
      modelReceipts.push({method:origin,finding_id:f.id,status:attempt.status,attempts:attempt.attempts});await processPanel.getByTestId('process-rag-output').waitFor()
    }
    await page.getByLabel('İnceleme adı',{exact:true}).fill('SYNTHETIC full upload acceptance')
    await page.getByRole('button',{name:'İncelemeyi kaydet',exact:true}).click();await page.getByRole('link',{name:'Dosyayı aç',exact:true}).click()
    await page.getByTestId('process-rag-output').waitFor();await page.getByTestId('rag-rationale-output').waitFor()
    const id=page.url().split('/').at(-1),savedResponse=await page.request.get(base+'/api/operator/cases/'+id);assert.equal(savedResponse.status(),200)
    const saved=await savedResponse.json();write('saved-case.json',saved)
    const progress=await page.getByTestId('review-progress').innerText()
    assert.ok(progress.includes('7 / 7 bulguda')&&progress.includes('5 kaynaklı, 2 yalnız olgusal'),progress)
    assert.deepEqual(saved.snapshot.result.process_rag_rationales,result.process_rag_rationales);assert.deepEqual(saved.snapshot.result.rag_rationales,result.rag_rationales)
    const report=await page.request.get(base+'/api/operator/cases/'+id+'/report');assert.equal(report.status(),200)
    const html=await report.text();assert.ok(html.includes('RAG ile kaynaklı LLM')&&html.includes('Süreç bulgusunun LLM'));fs.writeFileSync(path.join(output,'report.html'),html)
    await page.locator('summary').filter({hasText:'İnsan değerlendirmesi için dosya hazırla'}).click()
    for(const mode of ['records_only','reasoning_review']){
      await page.getByLabel('Değerlendirme dosyasının içeriği',{exact:true}).selectOption(mode)
      const pending=page.waitForEvent('download',{timeout:20000}),failure=page.getByRole('alert').waitFor({timeout:20000}).then(async()=>{throw Error(await page.getByRole('alert').innerText())})
      await page.getByRole('button',{name:'Değerlendirme dosyasını indir',exact:true}).click()
      const download=await Promise.race([pending,failure]),target=path.join(output,mode+'.json');await download.saveAs(target)
      const packet=JSON.parse(fs.readFileSync(target,'utf8'));assert.equal(packet.mode,mode)
      if(mode==='records_only'){assert.equal(packet.analysis,undefined);assert.ok(!JSON.stringify(packet).includes('"process_rag_rationales"'))}
      else{assert.deepEqual(packet.analysis.result,saved.snapshot.result);assert.equal(packet.analysis.targets.filter(t=>t.domain==='process').length,result.process_review.findings.length)}
    }
    await page.setViewportSize({width:390,height:844});await page.getByTestId('process-rag-output').scrollIntoViewIfNeeded()
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await page.screenshot({path:path.join(output,'mobile.png')})
    await page.setViewportSize({width:1440,height:1000})
    const expectedAdded=(await (await page.request.get(base+'/api/operator/cases')).json()).total
    await page.goto(base+'/yardim');const backupWait=page.waitForEvent('download');await page.getByRole('button',{name:'Yedek indir',exact:true}).click()
    const backup=await backupWait,backupFile=path.join(output,'backup.json.gz');await backup.saveAs(backupFile)
    await page.goto(restoreBase+'/yardim');pending=responseTo('/api/operator/backup/preview')
    await page.getByLabel('İnceleme yedeği',{exact:true}).setInputFiles(backupFile);response=await pending;assert.equal(response.status(),200,await response.text())
    const preview=await response.json();assert.ok(preview.new>=1);pending=responseTo('/api/operator/backup/restore');await page.getByRole('button',{name:preview.new+' yeni incelemeyi ekle',exact:true}).click()
    response=await pending;assert.equal(response.status(),200,await response.text());assert.equal((await response.json()).added,preview.new)
    assert.equal(preview.new+preview.existing+preview.conflicts,expectedAdded)
    await page.goto(restoreBase+'/dosyalar/'+id);await page.getByTestId('process-rag-output').waitFor();await page.getByTestId('rag-rationale-output').waitFor()
    const restored=await (await page.request.get(restoreBase+'/api/operator/cases/'+id)).json();assert.deepEqual(restored.snapshot,saved.snapshot)
    write('restored-case.json',restored)
    if(providerFixture&&memorySaver){
      await page.goto(base+'/dosyalar/'+id)
      await page.getByRole('link',{name:'Kayıtları yeniden incele',exact:true}).click()
      await review()
      assert.equal(await mainPanel.getByLabel('RAG açıklamasını düşük bellekle çalıştır',{exact:true}).isChecked(),false)
      const process=responseTo('/api/operator/process-review')
      await page.getByTestId('process-review-panel').getByRole('button',{name:'Süreç ve modeli incele',exact:true}).click()
      assert.equal((await process).status(),200)
      assert.equal(await processPanel.getByLabel('Süreç açıklamasını düşük bellekle çalıştır',{exact:true}).isChecked(),false)
    }
    assert.deepEqual(errors,[])
    const summary={passed:true,synthetic:true,provider_fixture:providerFixture,new_real_model_calls:providerFixture?0:modelReceipts.length,execution_profile:memorySaver?'memory_saver':'standard',origin_field_exercised:'user_supplied',current_uploads:['json','xlsx'],history_uploads:['json','xlsx'],invalid_status_rejected:true,
      current_records:{orders:3,invoices:7,payments:13,receipts:7},history:{train:30,calibration:20},model_receipts:modelReceipts,backup_restored_unchanged:true,
      full_and_blind_export:true,mobile_no_overflow:true,output}
    write('summary.json',summary);console.log(JSON.stringify(summary))
  }catch(error){write('failed-stage.json',{error:String(error),model_receipts:modelReceipts});fs.writeFileSync(path.join(output,'failure-page.txt'),await page.locator('body').innerText());await page.screenshot({path:path.join(output,'failure.png')});throw error}
  finally{await context.close();await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
