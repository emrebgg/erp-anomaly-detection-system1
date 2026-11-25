import assert from 'node:assert/strict'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base=process.env.BASE, storage=process.env.TEST_STORAGE_PATH, output=process.env.OUTPUT
assert(base && storage && output && ['127.0.0.1','localhost'].includes(new URL(base).hostname))
await mkdir(output,{recursive:true})
const get=async(path)=>{const r=await fetch(base+path);assert.equal(r.status,200,path);return r.json()}
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(),resolve(storage).toLowerCase())
const before=await get('/api/operator/dataset-library/performance'), cases=(await get('/api/operator/cases')).total
const browser=await chromium.launch({channel:'msedge',headless:true})
try {
 const context=await browser.newContext({viewport:{width:1440,height:1000},locale:'tr-TR',acceptDownloads:true})
 await context.addInitScript(()=>localStorage.setItem('masa.prefs',JSON.stringify({state:{whatsNewSeen:'2.0',tourDone:true},version:1})))
 const page=await context.newPage(), errors=[], posts=[]
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
 await page.goto(base+'/canli-fatura-analizi')
 await page.getByRole('heading',{name:'Donmuş model hazır',exact:true}).waitFor()
 assert.equal(posts.length,0)
 const raw=[{transaction_id:'canli-1',timestamp:'2024-01-01T12:00:00Z',buyer_id:'alici',supplier_id:'tedarikci',amount:100,payment_terms_days:30,supplier_bank_account:'banka',supplier_category:'software',buyer_country:'GB'},
  {transaction_id:'canli-2',timestamp:'2024-01-02T12:00:00Z',buyer_id:'alici',supplier_id:'tedarikci',amount:100.05,payment_terms_days:30,supplier_bank_account:'banka',supplier_category:'software',buyer_country:'GB'}]
 const input=page.getByLabel('Kendi işlem geçmişini yükle',{exact:false})
 await input.setInputFiles({name:'kendi-gecmisim.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(raw))})
 await page.getByText('kendi-gecmisim.json · 2 işlem hazır',{exact:true}).waitFor()
 assert.equal(posts.length,0)
 let response=page.waitForResponse(r=>r.url().endsWith('/live-invoices/runs') && r.request().method()==='POST')
 await page.getByRole('button',{name:'Yüklediğim veriyi analiz et',exact:true}).click()
 assert.equal((await response).status(),200)
 await page.getByText('Şimdi hesaplanan sonuç',{exact:true}).waitFor({timeout:30000})
 await page.getByText('Başarı ölçülmedi',{exact:true}).waitFor()
 let id=new URL(page.url()).searchParams.get('calisma');assert(id)
 assert.equal((await get('/api/operator/live-invoices/runs/'+id)).summary.metrics,null)
 await page.getByLabel('Canlı işlem filtresi').selectOption('all')
 await page.getByRole('button',{name:'canli-2',exact:true}).click()
 await page.locator('[aria-label="Canlı işlem gerekçesi"]').waitFor()
 const custom=await get('/api/operator/live-invoices/runs/'+id+'/record?record_id=canli-2')
 assert.equal(custom.references[0].transaction_id,'canli-1');assert.equal(Object.keys(custom.features).length,74)
 const uploadDownload=page.waitForEvent('download')
 await page.getByRole('button',{name:'İşlem kanıtını indir',exact:true}).click()
 const customPath=join(output,'uploaded-record-evidence.json');await(await uploadDownload).saveAs(customPath)
 assert.deepEqual(JSON.parse(await readFile(customPath,'utf8')),custom)
 await input.setInputFiles({name:'etiket-karismis.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify([{...raw[0],fraud_injected:true}]))})
 response=page.waitForResponse(r=>r.url().endsWith('/live-invoices/runs') && r.request().method()==='POST')
 await page.getByRole('button',{name:'Yüklediğim veriyi analiz et',exact:true}).click()
 assert.equal((await response).status(),422)
 await page.getByText('İşlem tamamlanamadı',{exact:true}).waitFor()
 assert.equal(await page.locator('[aria-label="Canlı analiz sonucu"]').count(),0)
 const demoResponse=page.waitForResponse(r=>r.url().endsWith('/live-invoices/demo-runs') && r.request().method()==='POST')
 await page.getByRole('button',{name:'100 bin işlemi şimdi analiz et',exact:true}).click()
 const started=await(await demoResponse).json();id=started.run_id
 await page.getByRole('progressbar',{name:'Canlı analiz ilerlemesi'}).waitFor()
 assert.equal(await page.getByRole('button',{name:'100 bin işlemi şimdi analiz et',exact:true}).isDisabled(),true)
 await page.getByText('Şimdi hesaplanan sonuç',{exact:true}).waitFor({timeout:180000})
 const state=await get('/api/operator/live-invoices/runs/'+id), m=state.summary.metrics
 assert.equal(state.status,'completed');assert.equal(state.summary.records,100000)
 assert.deepEqual({tp:m.tp,fp:m.fp,fn:m.fn,tn:m.tn},{tp:1400,fp:151,fn:100,tn:98349})
 assert.equal(state.summary.candidates,1551)
 for (const [k,value] of Object.entries({precision:1400/1551,recall:1400/1500,f1:2800/3051,accuracy:99749/100000})) assert(Math.abs(m[k]-value)<1e-12,k)
 const summary=page.locator('[aria-label="Canlı analiz sonucu"]')
 assert((await summary.innerText()).includes('%'+(m.precision*100).toLocaleString('tr-TR',{maximumFractionDigits:2})))
 await summary.screenshot({path:join(output,'01-computed-metrics.png')})
 for(const kind of ['tp','fp','fn','tn']) {
  await page.getByLabel('Canlı işlem filtresi').selectOption(kind)
  const r=await get('/api/operator/live-invoices/runs/'+id+'/rows?kind='+kind+'&limit=30')
  assert.equal(r.total,m[kind]);assert(r.rows.every(v=>v.outcome===kind))
  await page.getByRole('button',{name:r.rows[0].id,exact:true}).waitFor()
  if(kind==='fn'||kind==='fp') {
   await page.getByRole('button',{name:r.rows[0].id,exact:true}).click()
   await page.locator('[aria-label="Canlı işlem gerekçesi"] h2').filter({hasText:r.rows[0].id}).waitFor()
   const detail=await get('/api/operator/live-invoices/runs/'+id+'/record?record_id='+encodeURIComponent(r.rows[0].id))
   assert.equal(detail.run_id,id);assert.equal(detail.input_sha256,state.summary.input_sha256);assert.equal(detail.model_sha256,state.summary.model_sha256)
   assert.equal(detail.sensitivity.length,6);assert.equal(Object.keys(detail.features).length,74)
   for(const ref of detail.references) {assert(ref.timestamp<detail.record.timestamp);assert.equal(ref.buyer_id,detail.record.buyer_id);assert.equal(ref.supplier_id,detail.record.supplier_id)}
   await writeFile(join(output,kind+'-evidence.json'),JSON.stringify(detail,null,2))
   await page.locator('[aria-label="Canlı işlem gerekçesi"]').screenshot({path:join(output,'02-'+kind+'-history.png')})
  }
 }
 await page.getByLabel('Canlı işlem filtresi').selectOption('fn')
 await page.getByRole('button',{name:'Sonraki',exact:true}).click()
 const second=await get('/api/operator/live-invoices/runs/'+id+'/rows?kind=fn&offset=30&limit=30')
 await page.getByRole('button',{name:second.rows[0].id,exact:true}).waitFor()
 const exported=page.waitForEvent('download')
 await page.getByRole('link',{name:'Tüm sonuçları ve girdiyi indir',exact:true}).click()
 const fullPath=join(output,'full-live-result.json');await(await exported).saveAs(fullPath)
 const full=JSON.parse(await readFile(fullPath,'utf8'))
 assert.equal(full.records.length,100000);assert.equal(full.rows.length,100000)
 assert.deepEqual(full.state.summary,state.summary)
 assert.equal(new Set(full.rows.map(r=>r.id)).size,100000)
 const counts={tp:0,fp:0,fn:0,tn:0}
 for(const row of full.rows){assert.equal(row.predicted,row.score>=full.state.summary.threshold);counts[row.outcome]++}
 assert.deepEqual(counts,{tp:1400,fp:151,fn:100,tn:98349})
 await page.reload();await page.getByText('Şimdi hesaplanan sonuç',{exact:true}).waitFor()
 const layout=[]
 for(const width of [375,768,1440,1920]) {
  await page.setViewportSize({width,height:1000})
  const v=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}))
  assert(v.scroll<=v.width,JSON.stringify(v));layout.push(v)
  if(width===375)await page.screenshot({path:join(output,'03-mobile.png'),fullPage:true})
 }
 await page.route('**/api/operator/live-invoices',r=>r.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Model hazır değil'})}))
 await page.reload();await page.getByText('Canlı analiz hazır değil',{exact:true}).waitFor()
 assert.equal(await page.locator('[aria-label="Canlı analiz sonucu"]').count(),0)
 await page.unroute('**/api/operator/live-invoices');await page.reload();await page.getByText('Şimdi hesaplanan sonuç',{exact:true}).waitFor()
 assert.deepEqual(await get('/api/operator/dataset-library/performance'),before)
 assert.equal((await get('/api/operator/cases')).total,cases)
 assert.deepEqual(errors,[])
 assert.equal(posts.filter(p=>p.includes('/demo-runs')).length,1)
 assert.equal(posts.filter(p=>p.endsWith('/live-invoices/runs')).length,2)
 const result={passed:true,run_id:id,summary:state.summary,layout,uncaught_errors:errors,custom_upload_recomputed:true,labels_rejected:true,
  four_outcomes_verified:true,full_export_recounted:true,earlier_references_verified:true,reload_restored:true,not_ready_hides_results:true,
  previous_library_unchanged:true,user_case_count_unchanged:true,posts:posts.length}
 await writeFile(join(output,'acceptance.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result))
} finally {await browser.close()}
