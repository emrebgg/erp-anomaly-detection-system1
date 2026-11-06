// Synthetic records exercise the real local estimator, never establish accuracy.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const ts = require('typescript')
const { spawnSync } = require('node:child_process')
const root = path.resolve(__dirname, '../..'), cache = new Map()
function library(name) {
  if (cache.has(name)) return cache.get(name)
  const code = ts.transpileModule(fs.readFileSync(path.join(root, 'web/src/lib', name+'.ts'), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText
  const module = { exports: {} }; cache.set(name, module.exports)
  new Function('require', 'module', 'exports', code)(id => { assert.match(id, /^@\/lib\/[a-z-]+$/); return library(id.slice(6)) }, module, module.exports)
  return module.exports
}
const copy = value => JSON.parse(JSON.stringify(value))
async function main() {
  const python = path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
  const generated = spawnSync(python, ['-'], { cwd: root, encoding: 'utf8', timeout: 120000, maxBuffer: 16*1024*1024, input: `
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
with TemporaryDirectory(prefix='process-contract-') as folder:
 with TestClient(create_app(folder=Path(folder))) as c:
  demo=c.get('/api/operator/process-example').json()
  base=c.post('/api/procurement-legal/review',json=demo['target']).json()
  next=c.post('/api/operator/process-review',json=demo['options']|{'session_id':base['review_session_id'],'expected_analysis_sha256':base['analysis_sha256']}).json()
  response=c.post('/api/operator/cases',json={'session_id':next['review_session_id'],'expected_analysis_sha256':next['analysis_sha256'],'expected_process_sha256':next['process_review']['review_sha256'],'title':'SYNTHETIC process contract'})
  assert response.status_code==200,response.text
  print(json.dumps({'base':base,'next':next,'case':response.json()['case'],'examples':c.get('/api/procurement-legal/examples').json()['items']}))
` })
  assert.equal(generated.status, 0, generated.stderr || generated.error?.message)
  const fixture = JSON.parse(generated.stdout)
  const api = library('process-review'), { isReviewResult,isCaseInput } = library('procurement-legal'), { isCaseDetail } = library('local-workspace')
  for(const example of fixture.examples)assert.ok(isCaseInput(example.payload),example.id)
  assert.ok(isReviewResult(fixture.next)); assert.ok(isCaseDetail(fixture.case))
  assert.ok(api.isProcessUpdate(fixture.next, fixture.base)); assert.equal(api.isProcessUpdate(fixture.base, fixture.next), false)
  await api.verifyProcessDigest(fixture.next)
  const findings = api.commonFindings(fixture.next)
  assert.deepEqual(new Set(findings.map(f=>f.method)), new Set(['Süreç kuralı','ML modeli','Süreç madenciliği']))
  assert.ok(findings.every(f=>f.observation.length && f.processFinding))
  const review = library('local-review-packet')
  const packet = await review.makeLocalReviewPacket(fixture.case, 'reasoning_review')
  await review.validateLocalReviewPacket(packet)
  let checks = 10
  for (const mutation of ['record','event-date','event-id','group','process','flag']) {
    const next=copy(fixture.next), row=next.process_review.processes[0]
    if(mutation==='record')row.events[0].record.id='invented'
    if(mutation==='event-date')row.events[0].date='1900-01-01'
    if(mutation==='event-id')row.events[0].id='invented'
    if(mutation==='group')row.daily_groups[0].event_ids.push(row.daily_groups[0].event_ids[0])
    if(mutation==='process')next.process_review.findings[0].process_id='invented'
    if(mutation==='flag')next.process_review.learning.scores[0].flag=!next.process_review.learning.scores[0].flag
    assert.equal(isReviewResult(next),false,mutation);checks++
  }
  const changed=copy(fixture.next);changed.process_review.learning.scores[0].score+=.000001
  await assert.rejects(()=>api.verifyProcessDigest(changed));checks++
  const stale=copy(fixture.next);stale.submitted_exception='changed'
  assert.equal(api.isProcessUpdate(stale,fixture.base),false);checks++
  console.log(JSON.stringify({passed:true,checks,model:fixture.next.process_review.learning.models[0].state}))
}
main().catch(error=>{console.error(error);process.exitCode=1})
