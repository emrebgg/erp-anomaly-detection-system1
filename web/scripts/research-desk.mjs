import assert from 'node:assert/strict'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base=process.env.BASE, storage=process.env.TEST_STORAGE_PATH, output=process.env.OUTPUT
assert(base && storage && output && ['127.0.0.1','localhost'].includes(new URL(base).hostname))
await mkdir(output,{recursive:true})
const get=async(path)=>{const r=await fetch(base+path);assert.equal(r.status,200,path);return r.json()}
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(),resolve(storage).toLowerCase())
const before=await get('/api/operator/dataset-library/performance'), count=(await get('/api/operator/cases')).total
const data=await get('/api/operator/dataset-library/research'), validation=data.targeted_validation
assert.equal(data.error_analysis.datasets.length,5);assert.equal(data.review_queue.length,19)
assert.equal(validation.records,300000);assert.equal(validation.positive_support,4500)
assert.equal(validation.same_generator_only,true);assert.equal(validation.independent_real_world_test,false)
assert.equal(validation.fit_or_threshold_tuning_performed,false);assert.equal(validation.networks.length,3)
for(const d of data.error_analysis.datasets){
 const fields=[...new Set(d.cohorts.map(c=>c.field))].filter(f=>!f.includes('yalnız hata analizi'))
 for(const field of fields) for(const k of ['tp','fp','tn','fn']) assert.equal(d.cohorts.filter(c=>c.field===field).reduce((n,c)=>n+c[k],0),d.metrics[k])
}
const syn=data.error_analysis.datasets.find(d=>d.id==='synb2b')
assert.equal(syn.cohorts.find(c=>c.value==='T2_invoice_cycling').fn,64)
for(const c of syn.cohorts.filter(c=>c.field.includes('Yayıncı'))) assert.equal(c.precision,null)
for(const m of [...Object.values(validation.models),...validation.networks.flatMap(n=>Object.values(n.metrics))]){
 const {tp,fp,tn,fn}=m
 for(const [k,n] of Object.entries({accuracy:(tp+tn)/(tp+fp+tn+fn),precision:tp/(tp+fp),recall:tp/(tp+fn),f1:2*tp/(2*tp+fp+fn),balanced_accuracy:(tp/(tp+fn)+tn/(tn+fp))/2})) assert(Math.abs(Number(m[k])-n)<1e-10,k)
}
assert.equal(validation.models.past_v3.tp-validation.models.library.tp,634)
assert.equal(validation.models.library.fp-validation.models.past_v3.fp,132)
for(const c of data.review_queue){assert.equal(c.expert_review_state,'pending');assert.equal(c.expert_identity_verified,false);assert(c.automated_checks.finding_evidence_resolves);if(c.dataset_id.startsWith('tr_'))assert.equal(c.source_kind,'developer_synthetic')}
for(const c of data.review_queue.filter(c=>c.dataset_id==='synb2b_fresh')){assert.equal(c.source_kind,'synthetic_publisher');assert.equal(c.score_explanation.contributions.length,74);assert(Math.abs(Number(c.score_explanation.base_value)+c.score_explanation.contributions.reduce((n,v)=>n+Number(v.contribution),0)-Number(c.score_explanation.raw_score))<1e-8);assert.equal(c.score_explanation.causal,false)}
const browser=await chromium.launch({channel:'msedge',headless:true})
try{
 const ctx=await browser.newContext({viewport:{width:1440,height:1000},locale:'tr-TR',acceptDownloads:true})
 await ctx.addInitScript(()=>localStorage.setItem('masa.prefs',JSON.stringify({state:{whatsNewSeen:'2.0',tourDone:true},version:1})))
 const page=await ctx.newPage(),errors=[],posts=[]
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
 await page.goto(base+'/model-basarimi')
 await page.getByRole('link',{name:'Hatalar, uzman incelemesi ve sunum',exact:true}).click()
 await page.getByRole('heading',{name:'Doğrulama ve sunum',exact:true}).waitFor()
 const nav=page.getByRole('navigation',{name:'Araştırma adımları'})
 await nav.waitFor()
 for(const d of data.error_analysis.datasets) assert.equal(await page.getByRole('table',{name:d.name+' hata dilimleri',exact:true}).getByRole('row').count(),d.cohorts.length+1)
 await page.screenshot({path:join(output,'01-errors.png')})
 await nav.getByRole('button',{name:'Yeni değerlendirme',exact:true}).click()
 const table=page.getByRole('table',{name:'Yeni ağların model karşılaştırması'})
 assert.equal(await table.getByRole('row').count(),4)
 for(const id of ['library','past_v2','past_v3']) for(const key of ['precision','recall','f1','accuracy','balanced_accuracy']) assert((await table.innerText()).includes('%'+(Number(validation.models[id][key])*100).toLocaleString('tr-TR',{maximumFractionDigits:2})))
 await page.screenshot({path:join(output,'02-fresh-validation.png')})
 for(const n of validation.networks){await page.locator('summary').filter({hasText:'Ağ '+n.seed}).click();assert.equal(await page.getByRole('table',{name:`Ağ ${n.seed} anomali türleri`}).getByRole('row').count(),6)}
 const full=page.waitForEvent('download');await page.getByRole('button',{name:'Bütün kanıt paketini indir',exact:true}).click();await(await full).saveAs(join(output,'full-evidence.json'))
 assert.deepEqual(JSON.parse(await readFile(join(output,'full-evidence.json'),'utf8')),data)
 await nav.getByRole('button',{name:'Gerekçe incelemesi',exact:true}).click()
 const select=page.getByLabel('İncelenecek kayıt',{exact:true})
 for(const c of data.review_queue){await select.selectOption(c.id);await page.getByRole('heading',{name:c.case_id,exact:true}).waitFor();if(c.source_label===null)assert((await page.getByRole('article',{name:'İnceleme ve sunum kanıtı'}).innerText()).includes('Kaynak etiketi: yok'));if(c.score_explanation)assert.equal(await page.getByRole('table',{name:'Ölçülmüş model katkıları'}).getByRole('row').count(),7)}
 const chosen=data.review_queue.find(c=>c.llm.state==='accepted'&&c.llm.draft_text)
 await select.selectOption(chosen.id)
 const form=page.getByRole('region',{name:'İnsan değerlendirme formu'})
 assert.equal(await form.getByRole('combobox').count(),5)
 assert.equal(await form.getByLabel('İnceleyen kişinin adı',{exact:true}).inputValue(),'')
 for(const c of await form.getByRole('combobox').all())assert.equal(await c.inputValue(),'pending')
 await form.getByLabel('İnceleyen kişinin adı',{exact:true}).fill('Arayüz testi — uzman onayı değildir')
 for(const c of await form.getByRole('combobox').all())await c.selectOption('not_assessable')
 await form.getByLabel('Notlar ve istenecek belgeler',{exact:true}).fill('Yalnız form saklama ve aktarım kontrolü.')
 await form.getByRole('button',{name:'Formu tarayıcıda sakla',exact:true}).click()
 await page.goto(base+'/arastirma-masasi?bolum=uzman');await select.selectOption(chosen.id)
 assert.equal(await form.getByLabel('İnceleyen kişinin adı',{exact:true}).inputValue(),'Arayüz testi — uzman onayı değildir')
 const downloading=page.waitForEvent('download');await form.getByRole('button',{name:'İnceleme formunu indir',exact:true}).click();await(await downloading).saveAs(join(output,'human-form.json'))
 const exported=JSON.parse(await readFile(join(output,'human-form.json'),'utf8'))
 assert.equal(exported.status,'self_reported_form_complete');assert.equal(exported.expert_identity_verified,false);assert.equal(exported.semantic_accuracy,null);assert.equal(exported.legal_accuracy,null)
 await select.selectOption(data.review_queue.find(c=>c.id!==chosen.id).id)
 assert.equal(await form.getByLabel('İnceleyen kişinin adı',{exact:true}).inputValue(),'')
 for(const c of await form.getByRole('combobox').all())assert.equal(await c.inputValue(),'pending')
 await page.screenshot({path:join(output,'03-review.png')})
 await nav.getByRole('button',{name:'Hoca gösterimi',exact:true}).click()
 assert.equal(await page.getByRole('region',{name:'Hoca gösterim akışı'}).getByRole('listitem').count(),5)
 await page.getByRole('button',{name:'Yeni ağların ölçümlerini göster',exact:true}).click();await table.waitFor()
 for(const tab of ['Hata analizi','Yeni değerlendirme','Gerekçe incelemesi','Hoca gösterimi']){
  await nav.getByRole('button',{name:tab,exact:true}).click()
  for(const width of [375,768,1440,1920]){await page.setViewportSize({width,height:1000});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow/'+tab+'/'+width)}
 }
 await page.setViewportSize({width:375,height:1000});await page.getByRole('heading',{name:'Doğrulama ve sunum',exact:true}).scrollIntoViewIfNeeded();await page.screenshot({path:join(output,'04-mobile-showcase.png')})
 await page.route('**/api/operator/dataset-library/research',r=>r.fulfill({status:503,json:{detail:'Kanıt doğrulanamadı.'}}))
 await page.reload();await page.getByText('Araştırma kanıtı gösterilemedi',{exact:true}).waitFor();assert.equal(await nav.count(),0)
 await page.unroute('**/api/operator/dataset-library/research');await page.reload();await nav.waitFor()
 assert.deepEqual(errors,[]);assert.deepEqual(posts,[])
 assert.deepEqual(await get('/api/operator/dataset-library/performance'),before);assert.equal((await get('/api/operator/cases')).total,count)
 const after=await get('/api/operator/dataset-library/research');assert(after.review_queue.every(c=>c.expert_review_state==='pending'&&!c.expert_identity_verified));assert.equal(after.semantic_accuracy,null);assert.equal(after.legal_accuracy,null)
 await writeFile(join(output,'acceptance.json'),JSON.stringify({passed:true,all_five_error_sources:true,positive_only_precision_not_invented:true,new_networks:3,new_records:300000,independent_rate_checks:60,additional_true_positives:634,fewer_false_alarms:132,review_cases:19,all_source_evidence_bindings_resolve:true,four_step_tabs_passed:true,five_showcase_steps_passed:true,download_identical:true,review_persists_and_isolates_cases:true,no_fake_expert_approval:true,integrity_failure_hides_stale_data:true,responsive_tabs_and_widths:16,user_cases_unchanged:true,active_reports_unchanged:true,errors,posts},null,2))
 console.log('PASS: error cohorts, fresh metrics, human review and professor showcase')
}finally{await browser.close()}
