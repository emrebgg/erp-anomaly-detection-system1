// Synthetic human draft only; no actual expert assessment or model request.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{chromium}=require('playwright-core')
async function main(){
  const base=(process.argv[2]||'http://127.0.0.1:8795').replace(/\/$/,''),file=path.resolve(process.argv[3]),before=JSON.parse(fs.readFileSync(file,'utf8'))
  assert.ok(fs.statSync(file).size>2*1024*1024,'Must exercise an actual packet above the old limit')
  const output=path.resolve(__dirname,'../../output/playwright/large-local-review/run-'+Date.now());fs.mkdirSync(output,{recursive:true})
  const browser=await chromium.launch({channel:'msedge',headless:true}),page=await browser.newPage({acceptDownloads:true}),posts=[],errors=[]
  page.setDefaultTimeout(60000);page.on('dialog',d=>d.accept());page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
  try{
    await page.goto(base+'/degerlendirme');await page.getByLabel('Değerlendirme dosyası aç',{exact:true}).setInputFiles(file)
    await page.getByLabel('İncelemeci adı',{exact:true}).fill('TEST arayüz kontrolü; uzman görüşü değil')
    assert.equal(await page.getByLabel('Değerlendirilecek bölüm',{exact:true}).locator('option').count(),8)
    const pending=page.waitForEvent('download');await page.getByRole('button',{name:'Görüş dosyasını indir',exact:true}).click();const download=await pending,target=path.join(output,'review-draft.json');await download.saveAs(target)
    const after=JSON.parse(fs.readFileSync(target,'utf8'));assert.deepEqual(after.analysis,before.analysis);assert.deepEqual(after.evidence,before.evidence);assert.deepEqual(after.integrity,before.integrity)
    assert.equal(after.review.reviewer.name,'TEST arayüz kontrolü; uzman görüşü değil');assert.equal(after.expert_validated,false)
    assert.deepEqual(posts,[]);assert.deepEqual(errors,[])
    const summary={passed:true,packet_bytes:fs.statSync(file).size,seven_findings_visible:true,human_draft_downloaded:true,protected_result_unchanged:true,post_requests:0,expert_validation:false,output}
    fs.writeFileSync(path.join(output,'summary.json'),JSON.stringify(summary,null,2));console.log(JSON.stringify(summary))
  }catch(e){fs.writeFileSync(path.join(output,'failure.txt'),String(e)+'\n'+await page.locator('body').innerText());await page.screenshot({path:path.join(output,'failure.png')});throw e}
  finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
