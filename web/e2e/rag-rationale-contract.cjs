// Fake provider fixtures test transport/persistence, never model or legal quality.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const ts = require('typescript')
const { spawnSync } = require('node:child_process')
const { createHash } = require('node:crypto')
const root = path.resolve(__dirname, '../..')
const cache = new Map()
function library(name) {
  if (cache.has(name)) return cache.get(name)
  const code = ts.transpileModule(fs.readFileSync(path.join(root, 'web/src/lib', name+'.ts'), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText
  const module = { exports: {} }; cache.set(name, module.exports)
  new Function('require', 'module', 'exports', code)(id => { assert.match(id, /^@\/lib\/[a-z-]+$/); return library(id.slice(6)) }, module, module.exports)
  return module.exports
}
const canonical = value => library('model-rationales').canonicalDraftJSON(value)
const hash = value => createHash('sha256').update(canonical(value)).digest('hex')
const copy = value => JSON.parse(JSON.stringify(value))

async function main() {
  const python = path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
  const generated = spawnSync(python, ['-'], { cwd: root, encoding: 'utf8', timeout: 120000, maxBuffer: 16*1024*1024, input: `
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
import procurement_desktop.app as app_module
from tests.test_procurement_rag_rationales import FakeClient, body
app_module.local_model_client=FakeClient
with TemporaryDirectory(prefix='rag-contract-') as folder:
 with TestClient(app_module.create_app(folder=Path(folder))) as c:
  base=c.post('/api/procurement-legal/review',json=body()).json()
  req={'session_id':base['review_session_id'],'expected_analysis_sha256':base['analysis_sha256'],'finding_id':base['findings'][0]['id']}
  next=c.post('/api/operator/rag-rationales',json=req).json()
  saved=c.post('/api/operator/cases',json={'session_id':next['review_session_id'],'expected_analysis_sha256':next['analysis_sha256'],'expected_rag_rationales_sha256':next['rag_rationales']['bundle_sha256'],'title':'SYNTHETIC RAG contract'}).json()['case']
  print(json.dumps({'base':base,'next':next,'case':saved}))
` })
  assert.equal(generated.status, 0, generated.stderr || generated.error?.message)
  const fixture = JSON.parse(generated.stdout)
  const api = library('rag-rationales'), { isReviewResult } = library('procurement-legal'), { isCaseDetail } = library('local-workspace')
  const review = library('local-review-packet')
  assert.ok(isReviewResult(fixture.next)); assert.ok(isCaseDetail(fixture.case))
  assert.ok(api.isRagUpdate(fixture.next, fixture.base, fixture.next.findings[0].id))
  await api.verifyRagDigests(fixture.next.rag_rationales, fixture.next)
  const packet = await review.makeLocalReviewPacket(fixture.case, 'reasoning_review')
  assert.equal(review.assessmentAvailability(packet).draft, true)
  await review.validateLocalReviewPacket(packet)
  const records = await review.makeLocalReviewPacket(fixture.case, 'records_only')
  assert.equal(records.analysis, undefined)
  let checks = 6
  for (const mutation of ['fact', 'record', 'source', 'reply', 'model', 'context', 'date']) {
    const next = copy(fixture.next); const row = next.rag_rationales.attempts[0]
    if (mutation === 'fact') row.packet.facts[0].value = 'invented'
    if (mutation === 'record') row.packet.records[0].record.id = 'invented'
    if (mutation === 'source') row.packet.sources[0].excerpts[0].text = 'invented'
    if (mutation === 'reply') row.raw_reply += 'changed'
    if (mutation === 'model') row.response.model = 'other'
    if (mutation === 'context') row.packet.context.country = 'foreign'
    if (mutation === 'date') row.packet.transaction_dates = ['1900-01-01']
    row.packet_sha256 = hash(row.packet)
    const { bundle_sha256: _checksum, ...rest } = next.rag_rationales
    next.rag_rationales.bundle_sha256 = hash(rest)
    await assert.rejects(() => api.verifyRagDigests(next.rag_rationales, next), undefined, mutation)
    checks++
  }
  assert.equal(api.isRagUpdate(fixture.base, fixture.next, fixture.next.findings[0].id), false)
  console.log(JSON.stringify({ passed: true, checks: checks+1 }))
}
main().catch(error => { console.error(error); process.exitCode = 1 })
