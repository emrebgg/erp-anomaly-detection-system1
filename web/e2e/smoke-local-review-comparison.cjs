// Actual comparison UI with synthetic annotations. No model or persisted review.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{createHash}=require('node:crypto'),{chromium}=require('playwright-core')
async function main(){
 const base=(process.argv[2]||'http://127.0.0.1:8795').replace(/\/$/,''),fixtures=path.resolve(process.argv[3]||path.join(__dirname,'../../output/tests/review-comparison-fixtures'))
 const output=path.resolve(process.argv[4]||path.join(__dirname,'../../output/playwright/review-comparison/run-'+Date.now()));fs.mkdirSync(output,{recursive:true})
 const browser=await chromium.launch({channel:'msedge',headless:true}),page=await browser.newPage({viewport:{width:1440,height:1000},locale:'tr-TR'}),posts=[],errors=[]
 page.setDefaultTimeout(60000);page.on('dialog',d=>d.accept());page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
 const pick=async(side,name)=>{await page.getByLabel(side===0?'İlk incelemecinin dosyası':'İkinci incelemecinin dosyası',{exact:true}).setInputFiles(path.join(fixtures,name+'.json'));await page.getByTestId('comparison-input-'+side).getByText(name+'.json',{exact:true}).waitFor();await page.getByRole('button',{name:'Görüşleri karşılaştır',exact:true}).waitFor()}
 const compare=()=>page.getByRole('button',{name:'Görüşleri karşılaştır',exact:true}).click()
 try{
  let health
  for(let attempt=0;attempt<6;attempt++){try{const response=await page.request.get(base+'/api/operator/health',{timeout:10000});if(response.ok()){health=await response.json();break}}catch{}await new Promise(resolve=>setTimeout(resolve,1000))}
  assert.ok(health,'Local application did not become ready');assert.ok(path.resolve(health.storage_path).toLowerCase().startsWith((path.resolve(__dirname,'../../output/tests')+path.sep).toLowerCase()),'Use an isolated output/tests store')
  await page.goto(base+'/degerlendirme');await page.getByLabel('Değerlendirme dosyası aç',{exact:true}).setInputFiles(path.join(fixtures,'first.json'));await page.getByLabel('İncelemeci adı',{exact:true}).fill('TEST açık taslak korunmalı')
  await page.getByRole('link',{name:'İki görüşü karşılaştır',exact:true}).click();await pick(0,'first');await pick(1,'second');await compare();await page.getByTestId('review-comparison').waitFor()
  const metrics=page.getByTestId('comparison-metrics').getByRole('row').filter({hasText:'İşlem işareti'});assert.deepEqual(await metrics.locator('td').allTextContents(),['2 / 7','1','1','5','0'])
  assert.equal(await page.getByTestId('comparison-section').count(),8)
  await page.getByLabel('Gösterilecek bulgular',{exact:true}).selectOption('disagree');assert.equal(await page.getByTestId('comparison-section').count(),2)
  await page.getByLabel('Gösterilecek bulgular',{exact:true}).selectOption('evidence');assert.equal(await page.getByTestId('comparison-section').count(),2)
  await page.getByLabel('Gösterilecek bulgular',{exact:true}).selectOption('all')
  const pending=page.waitForEvent('download');await page.getByRole('button',{name:'Karşılaştırmayı indir',exact:true}).click();const download=await pending,file=path.join(output,'comparison.json');await download.saveAs(file)
  const report=JSON.parse(fs.readFileSync(file,'utf8')),expected=JSON.parse(fs.readFileSync(path.join(fixtures,'report.json'),'utf8'));assert.deepEqual(report.metrics,expected.metrics);assert.deepEqual(report.findings,expected.findings)
  const {comparison_sha256,...body}=report;assert.equal(comparison_sha256,createHash('sha256').update(JSON.stringify(body)).digest('hex'))
  await page.screenshot({path:path.join(output,'desktop.png')})
  await page.setViewportSize({width:390,height:844});await page.getByTestId('comparison-metrics').scrollIntoViewIfNeeded();assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await page.screenshot({path:path.join(output,'mobile.png')});await page.setViewportSize({width:1440,height:1000})
  await page.getByLabel('İkinci incelemecinin dosyası',{exact:true}).setInputFiles({name:'broken.json',mimeType:'application/json',buffer:Buffer.from('{"mode":"records_only","mode":"reasoning_review"}')});await page.getByRole('alert').filter({hasText:'yinelenen'}).waitFor();assert.equal(await page.getByTestId('review-comparison').count(),1)
  await pick(1,'foreign');assert.equal(await page.getByTestId('review-comparison').count(),0);await compare();await page.getByRole('alert').filter({hasText:'aynı kayıtlı incelemenin'}).waitFor()
  await pick(1,'blind');await compare();await page.getByRole('alert').filter({hasText:'görünümü aynı'}).waitFor()
  await pick(1,'first');await compare();await page.getByRole('alert').filter({hasText:'farklı incelemeci'}).waitFor()
  await pick(0,'blind-first');await pick(1,'blind');await compare();await page.getByText('Yalnız kayıtlar paketinde otomatik bulgu listesi yok; bulgu uyumu hesaplanmadı.',{exact:true}).waitFor();assert.equal(await page.getByTestId('comparison-section').count(),1)
  await page.getByRole('link',{name:'İnsan değerlendirmesine dön',exact:true}).click();assert.equal(await page.getByLabel('İncelemeci adı',{exact:true}).inputValue(),'TEST açık taslak korunmalı')
  assert.deepEqual(posts,[]);assert.deepEqual(errors,[])
  const summary={passed:true,app_version:health.version,same_evidence_two_reviews:true,separate_dimensions:true,uncertain_excluded_from_agreement:true,case_not_pooled:true,filters:true,report_download_verified:true,mismatches_rejected:true,invalid_file_preserves_report:true,existing_draft_preserved:true,mobile_no_overflow:true,post_requests:0,expert_validation:false,synthetic:true,output}
  fs.writeFileSync(path.join(output,'summary.json'),JSON.stringify(summary,null,2));console.log(JSON.stringify(summary))
 }catch(e){fs.writeFileSync(path.join(output,'failure.txt'),String(e)+'\n'+await page.locator('body').innerText());await page.screenshot({path:path.join(output,'failure.png')});throw e}
 finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
