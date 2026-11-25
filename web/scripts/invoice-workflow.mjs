import assert from 'node:assert/strict'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base=process.env.BASE, storage=process.env.TEST_STORAGE_PATH, output=process.env.OUTPUT, runId=process.env.RUN_ID
const phase=process.env.PHASE??'prepare'
assert(base&&storage&&output&&runId)
await mkdir(output,{recursive:true})
const get=async path=>{const r=await fetch(base+path);assert.equal(r.status,200,path);return r.json()}
const url='/api/operator/invoice-dossiers/runs/'+runId
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(),resolve(storage).toLowerCase())
const cases=(await get('/api/operator/cases')).total, before=await get('/api/operator/dataset-library/performance')
const browser=await chromium.launch({channel:'msedge',headless:true})
try {
 const ctx=await browser.newContext({viewport:{width:1440,height:1000},locale:'tr-TR',acceptDownloads:true})
 await ctx.addInitScript(()=>localStorage.setItem('masa.prefs',JSON.stringify({state:{whatsNewSeen:'2.0',tourDone:true},version:1})))
 const page=await ctx.newPage(),errors=[],posts=[]
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
 const pause=ms=>new Promise(r=>setTimeout(r,ms))
 const waitState=async predicate=>{const until=Date.now()+300000;let value;while(Date.now()<until){value=await get(url);if(predicate(value))return value;await pause(1000)}throw new Error(JSON.stringify(value))}
 if(phase==='prepare') {
  await page.goto(base+'/canli-fatura-analizi?calisma='+runId)
  await page.getByText('Şimdi hesaplanan sonuç',{exact:true}).waitFor({timeout:30000})
  const start=page.waitForResponse(r=>r.url().endsWith('/'+runId+'/prepare')&&r.request().method()==='POST')
  await page.getByRole('button',{name:'Adayların inceleme dosyalarını hazırla',exact:true}).click()
  assert.equal((await start).status(),200)
  await page.getByRole('heading',{name:'Fatura inceleme dosyaları',exact:true}).waitFor()
  const state=await waitState(v=>v.state==='completed'||v.state==='failed')
  assert.equal(state.state,'completed');assert.equal(state.dossiers,1551);assert.equal(state.scan.records,100000)
  assert.equal(state.llm_accepted,0);assert.equal(state.human_complete,0);assert.equal(state.legal_scope_abstentions,1551);assert.equal(state.rag_retrieved,0)
  await page.locator('[aria-label="Fatura inceleme aşamaları"]').getByText('Kanıt paketi hazır',{exact:true}).waitFor()
  await page.locator('[aria-label="Fatura inceleme aşamaları"]').screenshot({path:join(output,'01-stage-counts.png')})
  await page.locator('[aria-label="Kapsam kontrol matrisi"]').waitFor()
  assert.equal(await page.locator('[aria-label="Kapsam kontrol matrisi"] h3').count(),6)
  const download=page.waitForEvent('download')
  await page.getByRole('link',{name:'Bütün inceleme dosyalarını indir',exact:true}).click()
  const path=join(output,'prepared-dossiers.json');await(await download).saveAs(path)
  const full=JSON.parse(await readFile(path,'utf8'));assert.equal(full.records.length,1551);assert.equal(full.scan_records.length,100000)
  const raw=new Map(full.scan_records.map(r=>[r.transaction_id,r])), scores=new Map(full.scan_records.map((r,i)=>[r.transaction_id,full.scan_scores[i]]))
  for(const value of full.records){
   const p=value.packet,d=p.inference;assert.equal(p.run_id,runId);assert.deepEqual(d.record,raw.get(p.record_id));assert.equal(d.score,scores.get(p.record_id));assert.equal(d.predicted,true)
   assert.equal(p.rag.matches.length,0);assert.equal(p.rag.retrieval_performed,false);assert(p.scope_checks.every(c=>c.state==='scope_abstention'))
   assert.equal(value.attempts.length,0);assert.equal(value.review.status,'pending')
   for(const ref of d.references){assert.deepEqual(ref,raw.get(ref.transaction_id));assert(ref.timestamp<d.record.timestamp)}
  }
  const targets=[]
  for(const target of [true,false,true]){const p=full.records.find(v=>v.packet.inference.source_label===target&&!targets.includes(v.packet.record_id));assert(p);targets.push(p.packet.record_id)}
  await writeFile(join(output,'targets.json'),JSON.stringify(targets))
  await writeFile(join(output,'prepare.json'),JSON.stringify({passed:true,run_id:runId,records:100000,dossiers:1551,all_source_bindings_verified:true,all_previous_references_verified:true,scope_abstentions:1551,real_llm_calls:0,human_complete:0,existing_cases_unchanged:true},null,2))
 } else if(phase==='drafts') {
  const targets=JSON.parse(await readFile(join(output,'targets.json'),'utf8'))
  await page.goto(base+'/fatura-dosyalari?tarama='+runId+'&kayit='+encodeURIComponent(targets[0]))
  await page.locator('[aria-label="Saklanan fatura incelemesi"] h2').filter({hasText:targets[0]}).waitFor({timeout:30000})
  const initial=await get(url),needed=3-initial.llm_accepted
  if(needed>0){
   await page.getByLabel('Gerekçe turundaki kayıt sayısı').fill('3')
   const start=page.waitForResponse(r=>r.url().endsWith('/'+runId+'/drafts')&&r.request().method()==='POST')
   await page.getByRole('button',{name:'Sıradaki kayıtları açıkla',exact:true}).click()
   assert.equal((await start).status(),200)
  }
  const state=await waitState(v=>v.jobs.length&& !['running','cancelling'].includes(v.jobs[0].status))
  assert.equal(state.jobs[0].processed,3);assert.equal(state.llm_accepted,3,JSON.stringify(state.jobs[0]));assert.equal(state.llm_failed,0)
  const rows=await get(url+'/records'), accepted=rows.rows.filter(r=>r.llm_state==='accepted');assert.equal(accepted.length,3)
  for(const row of accepted){
   const p=await get(url+'/record?record_id='+encodeURIComponent(row.record_id));const receipt=p.attempts.at(-1)
   assert.equal(receipt.state,'accepted');assert(receipt.responses.length>0);assert(receipt.responses.at(-1).done)
   assert.equal(receipt.model_identity.model,'gemma4:12b-it-q4_K_M');assert.equal(receipt.model_identity.local,true)
   assert(!receipt.request.messages.at(-1).content.includes('source_label'));assert(!receipt.request.messages.at(-1).content.includes('fraud_injected'))
   assert(receipt.draft.every(d=>!d.source_ids.length&&d.evidence_ids.every(i=>[p.packet.record_id,...p.packet.inference.references.map(r=>r.transaction_id)].includes(i))))
   await writeFile(join(output,'receipt-'+accepted.indexOf(row)+'.json'),await(await fetch(base+url+'/record?record_id='+encodeURIComponent(row.record_id))).text())
  }
  const selected=accepted[0].record_id
  await page.goto(base+'/fatura-dosyalari?tarama='+runId+'&kayit='+encodeURIComponent(selected))
  const prose=page.locator('[aria-label="Saklanan yerel model gerekçesi"]');await prose.getByText('Yanıt kaydedildi',{exact:false}).waitFor()
  await prose.screenshot({path:join(output,'02-real-model-draft.png')})
  await page.getByLabel('İnceleyen',{exact:true}).fill('Otomatik akış testi — uzman onayı değildir')
  await page.getByLabel('İnceleme notları',{exact:true}).fill('Yalnız formun saklanması kontrol edildi. Gerekçenin anlamı veya hukuki doğruluğu değerlendirilmedi; bütün ölçütler bekliyor.')
  await page.getByRole('button',{name:'İnsan incelemesini kaydet',exact:true}).click()
  await page.getByText('İnsan incelemesi bu bilgisayarda saklandı.',{exact:true}).waitFor()
  await page.reload();await page.getByLabel('İnceleyen',{exact:true}).waitFor()
  assert.equal(await page.getByLabel('İnceleyen',{exact:true}).inputValue(),'Otomatik akış testi — uzman onayı değildir')
  const saved=await get(url+'/record?record_id='+encodeURIComponent(selected));assert.equal(saved.review.status,'pending');assert.equal(saved.review.expert_identity_verified,false)
  assert.equal((await get(url)).human_complete,0)
  const report=await ctx.newPage();await report.goto(base+url+'/report?record_id='+encodeURIComponent(selected));await report.getByRole('heading',{name:'Canlı fatura inceleme raporu'}).waitFor()
  assert((await report.locator('body').innerText()).includes(saved.attempts.at(-1).draft[0].text));await report.screenshot({path:join(output,'03-report.png'),fullPage:true});await report.close()
  const layouts=[];for(const width of [375,768,1440,1920]){await page.setViewportSize({width,height:1000});const d=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}));assert(d.scroll<=width,JSON.stringify(d));layouts.push(d)}
  await writeFile(join(output,'drafts.json'),JSON.stringify({passed:true,run_id:runId,real_local_model_records:3,validated_model_digest:saved.attempts.at(-1).model_identity.model_digest,all_requests_and_responses_preserved:true,no_evaluation_labels_in_prompt:true,legal_sources_invented:false,review_persisted_but_pending:true,human_complete:0,printable_report_passed:true,layouts},null,2))
 } else if(phase==='native-one') {
  const rows=await get(url+'/records'), target=rows.rows.find(r=>r.llm_state==='not_requested');assert(target)
  await page.goto(base+'/fatura-dosyalari?tarama='+runId+'&kayit='+encodeURIComponent(target.record_id))
  await page.locator('[aria-label="Saklanan fatura incelemesi"] h2').filter({hasText:target.record_id}).waitFor({timeout:30000})
  const start=page.waitForResponse(r=>r.url().endsWith('/'+runId+'/drafts')&&r.request().method()==='POST')
  await page.getByRole('button',{name:'Bu işlem için yerel modelle gerekçe yaz',exact:true}).click();assert.equal((await start).status(),200)
  const state=await waitState(v=>v.jobs[0].status!=='running');assert.equal(state.jobs[0].accepted,1);assert.equal(state.llm_accepted,4)
  const saved=await get(url+'/record?record_id='+encodeURIComponent(target.record_id));assert.equal(saved.attempts.at(-1).state,'accepted')
  await writeFile(join(output,'native-real-receipt.json'),await(await fetch(base+url+'/record?record_id='+encodeURIComponent(target.record_id))).text())
  await writeFile(join(output,'native-one.json'),JSON.stringify({passed:true,real_new_local_model_calls:1,total_saved_local_model_records:4,previous_three_preserved:true,human_complete:state.human_complete},null,2))
 } else if(phase==='reopen') {
  await page.goto(base+'/fatura-dosyalari?tarama='+runId)
  await page.locator('[aria-label="Fatura inceleme aşamaları"]').waitFor({timeout:30000})
  const expected=Number(process.env.EXPECTED_LLM??3)
  const s=await get(url);assert.equal(s.dossiers,1551);assert.equal(s.llm_accepted,expected);assert.equal(s.human_complete,0)
  assert.equal((await get('/api/operator/live-invoices/runs/'+runId)).status,'completed')
  await page.locator('[aria-label="Fatura inceleme aşamaları"]').screenshot({path:join(output,'04-reopened-stage-counts.png')})
  await page.getByRole('link',{name:'Seçili dosyayı indir',exact:true}).waitFor()
  const displayed=await page.locator('[aria-label="Saklanan fatura incelemesi"] h2').first().innerText()
  const raw=await(await fetch(base+url+'/record?record_id='+encodeURIComponent(displayed))).text()
  const download=page.waitForEvent('download');await page.getByRole('link',{name:'Seçili dosyayı indir',exact:true}).click()
  const file=join(output,'downloaded-single-dossier.json');await(await download).saveAs(file)
  assert.equal(await readFile(file,'utf8'),raw)
  await writeFile(join(output,'reopen.json'),JSON.stringify({passed:true,run_id:runId,dossiers:1551,llm_receipts:expected,original_100k_live_run_restored:true,no_model_call_on_reopen:posts.every(p=>!p.endsWith('/drafts'))},null,2))
 }
 assert.deepEqual(errors,[]);assert.deepEqual(await get('/api/operator/dataset-library/performance'),before);assert.equal((await get('/api/operator/cases')).total,cases)
 console.log('PASS invoice workflow '+phase)
} finally {await browser.close()}
