// Fake responses verify bindings/persistence, not model or legal correctness.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),ts=require('typescript')
const {spawnSync}=require('node:child_process'),{createHash}=require('node:crypto')
const root=path.resolve(__dirname,'../..'),cache=new Map()
function library(name){if(cache.has(name))return cache.get(name);const compiled=ts.transpileModule(fs.readFileSync(path.join(root,'web/src/lib',name+'.ts'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const module={exports:{}};cache.set(name,module.exports);new Function('require','module','exports',compiled)(id=>{assert.match(id,/^@\/lib\/[a-z-]+$/);return library(id.slice(6))},module,module.exports);return module.exports}
const copy=v=>JSON.parse(JSON.stringify(v)),hash=v=>createHash('sha256').update(library('model-rationales').canonicalDraftJSON(v)).digest('hex')
async function main(){
  const generated=spawnSync(path.join(root,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python'),['-'],{cwd:root,encoding:'utf8',timeout:120000,maxBuffer:16*1024*1024,input:`
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
import procurement_desktop.app as app
from tests.test_procurement_process_rag import FakeClient,target,select
from procurement_process.examples import demo
from procurement_desktop.progress import summary
app.local_model_client=FakeClient
with TemporaryDirectory(prefix='process-rag-contract-') as folder:
 with TestClient(app.create_app(folder=Path(folder))) as c:
  initial=c.post('/api/procurement-legal/review',json=target()).json()
  before=c.post('/api/operator/process-review',json=demo()['options']|{'session_id':initial['review_session_id'],'expected_analysis_sha256':initial['analysis_sha256']}).json()
  current=before
  for origin in ('machine_learning','workflow_rule'):
   response=c.post('/api/operator/process-rag-rationales',json={'session_id':current['review_session_id'],'expected_analysis_sha256':current['analysis_sha256'],'expected_process_sha256':current['process_review']['review_sha256'],'expected_process_rag_sha256':current.get('process_rag_rationales',{}).get('bundle_sha256'),'finding_id':select(current,origin)})
   assert response.status_code==200,response.text
   current=response.json()
  saved=c.post('/api/operator/cases',json={'session_id':current['review_session_id'],'expected_analysis_sha256':current['analysis_sha256'],'expected_process_sha256':current['process_review']['review_sha256'],'expected_process_rag_sha256':current['process_rag_rationales']['bundle_sha256'],'title':'SYNTHETIC process drafts'})
  assert saved.status_code==200,saved.text
  changed=c.post('/api/operator/process-review',json=demo()['options']|{'acceptance_before_settlement':False,'session_id':current['review_session_id'],'expected_analysis_sha256':current['analysis_sha256'],'expected_process_sha256':current['process_review']['review_sha256']})
  assert changed.status_code==200,changed.text
  no_history=c.post('/api/operator/process-review',json={'reference':None,'calibration_start':None,'session_id':initial['review_session_id'],'expected_analysis_sha256':initial['analysis_sha256']})
  assert no_history.status_code==200,no_history.text
  print(json.dumps({'initial':initial,'before':before,'next':current,'case':saved.json()['case'],'recalculated':changed.json(),'no_history':no_history.json(),'server_progress':summary(current)}))
`})
  assert.equal(generated.status,0,generated.stderr||generated.error?.message)
  const fixture=JSON.parse(generated.stdout),api=library('process-rag'),legal=library('procurement-legal'),review=library('local-review-packet')
  assert.ok(legal.isReviewResult(fixture.next));assert.ok(library('local-workspace').isCaseDetail(fixture.case))
  const bundle=await api.verifyProcessRag(fixture.next)
  const progress=library('review-progress')
  assert.deepEqual(progress.reviewProgress(fixture.next),fixture.server_progress)
  assert.equal(progress.reviewProgress(fixture.initial).mlState,'process_not_run')
  assert.equal(progress.reviewProgress(fixture.no_history).mlState,'history_not_supplied')
  assert.equal(progress.reviewProgress(fixture.next).drafted,2)
  assert.equal(progress.reviewProgress(fixture.next).sourceGrounded,1)
  assert.equal(progress.reviewProgress(fixture.next).factualOnly,1)
  assert.deepEqual(bundle.attempts.map(a=>a.packet.reasoning_mode),['evidence_only','source_grounded'])
  assert.ok(library('process-review').isProcessUpdate(fixture.recalculated,fixture.next))
  const one=copy(fixture.next);one.process_rag_rationales.attempts.pop();one.process_rag_rationales.bundle_sha256=hash(Object.fromEntries(Object.entries(one.process_rag_rationales).filter(([k])=>k!=='bundle_sha256')))
  assert.ok(api.isProcessRagUpdate(one,fixture.before,one.process_rag_rationales.attempts[0].finding_id))
  const packet=await review.makeLocalReviewPacket(fixture.case,'reasoning_review');await review.validateLocalReviewPacket(packet,fixture.case)
  const processTargets=packet.analysis.targets.filter(t=>t.domain==='process');assert.equal(processTargets.length,fixture.next.process_review.findings.length)
  for(const attempt of bundle.attempts)assert.equal(review.assessmentAvailability(packet,'process:'+attempt.finding_id).draft,true)
  assert.ok(packet.evidence.records.some(r=>r.domain==='process'&&r.original_id.startsWith('TRAIN')))
  const blind=await review.makeLocalReviewPacket(fixture.case,'records_only');await review.validateLocalReviewPacket(blind)
  const blindJSON=JSON.stringify(blind);for(const field of ['process_review','process_rag_rationales','calibration_scores','tree_sha256'])assert.ok(!blindJSON.includes('"'+field+'"'),field)
  let checks=18
  for(const mutation of ['event','facts','mode','date','process_hash','source','output','null-source','null-connection','null-message']){
    const changed=copy(fixture.next),row=changed.process_rag_rationales.attempts[1]
    if(mutation==='event')row.packet.events[0].record.id='foreign'
    if(mutation==='facts')row.packet.facts[0].value='foreign'
    if(mutation==='mode')row.packet.reasoning_mode='evidence_only'
    if(mutation==='date')row.packet.transaction_dates=['1900-01-01']
    if(mutation==='process_hash')changed.process_rag_rationales.process_review_sha256='b'.repeat(64)
    if(mutation==='source')row.packet.sources[0].excerpts[0].text='foreign'
    if(mutation==='output')row.output.case_summary='foreign'
    if(mutation==='null-source')row.packet.sources[0]=null
    if(mutation==='null-connection')row.output.connections[0]=null
    if(mutation==='null-message')row.request.messages[1]=null
    row.packet_sha256=hash(row.packet)
    const {bundle_sha256:_old,...body}=changed.process_rag_rationales;changed.process_rag_rationales.bundle_sha256=hash(body)
    await assert.rejects(()=>api.verifyProcessRag(changed),undefined,mutation);checks++
  }
  console.log(JSON.stringify({passed:true,checks,drafts:bundle.attempts.length,blind_history_records:blind.evidence.records.filter(r=>r.domain==='process').length}))
}
main().catch(e=>{console.error(e);process.exitCode=1})
