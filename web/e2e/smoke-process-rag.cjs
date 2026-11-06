// Real local model. Run only against an isolated test store.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),ts=require('typescript')
const {chromium}=require('playwright-core'),base=(process.argv[2]||'http://127.0.0.1:8795').replace(/\/$/,'')
const cache=new Map()
function library(name){if(cache.has(name))return cache.get(name);const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,'../src/lib',name+'.ts'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const module={exports:{}};cache.set(name,module.exports);new Function('require','module','exports',code)(id=>{assert.match(id,/^@\/lib\/[a-z-]+$/);return library(id.slice(6))},module,module.exports);return module.exports}
async function main(){
  const output=path.resolve(process.argv[3]||path.join(__dirname,'../../output/playwright/process-rag/run-'+Date.now()));fs.mkdirSync(output,{recursive:true})
  const browser=await chromium.launch({channel:'msedge',headless:true}),context=await browser.newContext({viewport:{width:1440,height:1000},locale:'tr-TR'})
  const page=await context.newPage();page.setDefaultTimeout(180000);const errors=[];page.on('pageerror',e=>errors.push(e.message))
  try{
    await page.goto(base+'/satin-alma-inceleme?example=process_history_demo')
    await page.getByRole('button',{name:'İncelemeyi başlat',exact:true}).click()
    const processPanel=page.getByTestId('process-review-panel');await processPanel.getByRole('button',{name:'Bu örneğin geçmişini kullan',exact:true}).click()
    await processPanel.getByText('Sentetik geçmiş örneği',{exact:false}).waitFor()
    const modelWait=page.waitForResponse(r=>r.url().endsWith('/api/operator/process-review')&&r.request().method()==='POST')
    await processPanel.getByRole('button',{name:'Süreç ve modeli incele',exact:true}).click()
    const modelResponse=await modelWait;assert.equal(modelResponse.status(),200);let result=await modelResponse.json()
    await processPanel.getByTestId('process-review-output').waitFor()
    const panel=page.getByTestId('process-rag-panel')
    const receipts=[]
    for(const origin of ['machine_learning','process_mining','workflow_rule']){
      const finding=result.process_review.findings.find(f=>f.origin===origin);assert.ok(finding,origin)
      await panel.getByLabel('Açıklanacak süreç bulgusu',{exact:true}).selectOption(finding.id)
      const wait=page.waitForResponse(r=>r.url().endsWith('/api/operator/process-rag-rationales')&&r.request().method()==='POST')
      await panel.getByRole('button',{name:'Süreç bulgusunu LLM ile açıkla',exact:true}).click()
      const response=await wait;assert.equal(response.status(),200);result=await response.json()
      const bundle=result.process_rag_rationales,attempt=bundle.attempts.at(-1)
      fs.writeFileSync(path.join(output,origin+'-attempt.json'),JSON.stringify({policy_sha256:bundle.policy_sha256,attempt},null,2))
      assert.equal(attempt.status,'llm_draft',origin+': '+attempt.failure_code)
      assert.equal(attempt.packet.reasoning_mode,origin==='workflow_rule'?'source_grounded':'evidence_only')
      assert.equal(attempt.output.connections.length>0,origin==='workflow_rule')
      await panel.getByTestId('process-rag-output').waitFor()
      assert.ok((await panel.innerText()).includes(attempt.output.case_summary))
      receipts.push({origin,status:attempt.status,reasoning_mode:attempt.packet.reasoning_mode,model_calls:attempt.attempts})
    }
    const downloadWait=page.waitForEvent('download');await panel.getByRole('button',{name:'Süreç LLM ve RAG kaydını indir',exact:true}).click()
    const download=await downloadWait,receipt=path.join(output,'surec-llm-rag-kaydi.json');await download.saveAs(receipt)
    assert.deepEqual(JSON.parse(fs.readFileSync(receipt,'utf8')),result.process_rag_rationales)
    await panel.getByTestId('process-rag-output').scrollIntoViewIfNeeded();await page.screenshot({path:path.join(output,'process-rag-desktop.png')})
    await page.getByLabel('İnceleme adı',{exact:true}).fill('SYNTHETIC UI process RAG drafts')
    await page.getByRole('button',{name:'İncelemeyi kaydet',exact:true}).click()
    await page.getByRole('link',{name:'Dosyayı aç',exact:true}).click();await page.getByTestId('process-rag-output').waitFor()
    const savedId=new URL(page.url()).pathname.split('/').at(-1),savedResponse=await page.request.get(`${base}/api/operator/cases/${savedId}`)
    assert.equal(savedResponse.status(),200);const saved=await savedResponse.json();fs.writeFileSync(path.join(output,'saved-case.json'),JSON.stringify(saved,null,2))
    assert.deepEqual(saved.snapshot.result.process_rag_rationales,result.process_rag_rationales)
    await library('process-rag').verifyProcessRag(saved.snapshot.result)
    const expert=library('local-review-packet'),packet=await expert.makeLocalReviewPacket(saved,'reasoning_review');await expert.validateLocalReviewPacket(packet,saved)
    for(const attempt of result.process_rag_rationales.attempts)assert.equal(expert.assessmentAvailability(packet,'process:'+attempt.finding_id).draft,true)
    fs.writeFileSync(path.join(output,'human-review-packet.json'),JSON.stringify(packet,null,2))
    const blind=await expert.makeLocalReviewPacket(saved,'records_only');await expert.validateLocalReviewPacket(blind,saved)
    assert.equal(blind.analysis,undefined)
    const report=await page.request.get(`${base}/api/operator/cases/${savedId}/report`);assert.equal(report.status(),200)
    const html=await report.text();assert.ok(html.includes('Süreç bulgusunun LLM açıklaması')&&html.includes('Hukuki dayanak tamamlanmadı.'))
    fs.writeFileSync(path.join(output,'process-rag-report.html'),html)
    await page.setViewportSize({width:390,height:844});await page.getByTestId('process-rag-output').scrollIntoViewIfNeeded()
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await page.screenshot({path:path.join(output,'process-rag-mobile.png')})
    assert.deepEqual(errors,[])
    const summary={passed:true,receipts,model_calls:receipts.reduce((n,r)=>n+r.model_calls,0),expert_draft_targets:packet.review.findings.filter(f=>f.model_draft===null).length,
      checks:['real-local-llm','factual-and-source-modes','download','save-reopen','report','human-full-and-blind-export','mobile'],output}
    fs.writeFileSync(path.join(output,'browser-summary.json'),JSON.stringify(summary,null,2));console.log(JSON.stringify(summary))
  }catch(error){fs.writeFileSync(path.join(output,'failure-page.txt'),await page.locator('body').innerText());await page.screenshot({path:path.join(output,'failure.png')});throw error}
  finally{await context.close();await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1})
