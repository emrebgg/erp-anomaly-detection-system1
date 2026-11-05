// Real server-produced fixtures with a fake provider; no legal-quality scoring.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const ts = require('typescript')
const { spawnSync } = require('node:child_process')
const cache = new Map()
function library(name) {
  if (cache.has(name)) return cache.get(name)
  const file = path.resolve(__dirname, `../src/lib/${name}.ts`)
  const code = ts.transpileModule(fs.readFileSync(file,'utf8'), { compilerOptions:{ module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022 } }).outputText
  const module = { exports:{} }; cache.set(name,module.exports)
  new Function('require','module','exports',code)(id => { assert.match(id,/^@\/lib\/[a-z-]+$/); return library(id.slice('@/lib/'.length)) },module,module.exports)
  return module.exports
}
const copy = v => JSON.parse(JSON.stringify(v))
async function main() {
  const api = library('model-rationales'), { isReviewResult } = library('procurement-legal'), { isCaseDetail } = library('local-workspace')
  const review = library('local-review-packet'), checks = []
  const root = path.resolve(__dirname,'../..')
  const venv = path.join(root,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python')
  const generated = spawnSync(process.env.PYTHON || (fs.existsSync(venv)?venv:'python'), ['-m','research_tools.model_draft_contract_fixtures'], { cwd:root, encoding:'utf8', timeout:120000, maxBuffer:32*1024*1024 })
  assert.equal(generated.status,0,generated.error?.message || generated.stderr)
  const rows = JSON.parse(generated.stdout)
  assert.deepEqual(rows.map(r => r.section),['main','tender','contract','budget'])
  const check = async (name, fn) => { await fn(); checks.push(name) }
  for (const row of rows) {
    const bundle = row.result.model_rationales
    await check(row.section+' result and source bindings', async () => {
      assert.ok(isReviewResult(row.result)); assert.ok(isCaseDetail(row.case))
      assert.ok(api.isModelRationales(bundle,row.result)); assert.ok(await api.verifyDraftDigests(bundle,row.result))
      assert.ok(api.isDraftUpdate(row.result,row.before,row.section,row.finding_id))
      assert.equal(api.latestDrafts(bundle).length,1)
      assert.equal(bundle.semantic_validation,false); assert.equal(bundle.legal_validation,false)
      assert.equal(bundle.model_origin_authenticated,false)
    })
    await check(row.section+' full expert export retains prose and raw response', async () => {
      const full = await review.makeLocalReviewPacket(row.case,'reasoning_review')
      const parsed = await review.readLocalReviewPacket(new File([review.localReviewJSON(full)],'full.json',{type:'application/json'}),row.case)
      assert.deepEqual(parsed.analysis.result.model_rationales,bundle)
      assert.equal(review.assessmentAvailability(parsed).model,false,'Prose must not be labelled a model selection')
      assert.equal(review.assessmentAvailability(parsed).explanation,true)
      assert.equal(review.assessmentAvailability(parsed).draft,true)
      assert.equal(parsed.review.case_assessment.model_draft,null)
      assert.equal(parsed.review.case_assessment.grounded_explanation,null)
      const grade=Object.keys(review.GRADES).find(k=>k!=='not_available')
      parsed.review.case_assessment.model_draft=grade
      const graded=await review.validateLocalReviewPacket(parsed,row.case)
      assert.equal(graded.review.case_assessment.model_draft,grade)
      parsed.review.case_assessment.model_draft='not_available'
      await assert.rejects(()=>review.validateLocalReviewPacket(parsed,row.case))
    })
    await check(row.section+' blind export hides all model prose', async () => {
      const blind = await review.makeLocalReviewPacket(row.case,'records_only'), text = review.localReviewJSON(blind)
      for (const key of ['model_rationales','raw_reply','case_summary','rule_application']) assert.ok(!text.includes('"'+key+'"'),key)
      assert.equal(blind.analysis,undefined)
      assert.equal(review.assessmentAvailability(blind).draft,false)
      assert.equal(blind.review.case_assessment.model_draft,undefined)
      blind.review.case_assessment.model_draft='good'
      await assert.rejects(()=>review.validateLocalReviewPacket(blind,row.case))
    })
    await check(row.section+' changed calculations cannot be smuggled through a draft update', () => {
      const bad=copy(row.result);bad.controls[0].evaluated+=1
      assert.equal(api.isDraftUpdate(bad,row.before,row.section,row.finding_id),false)
      bad.controls=copy(row.result.controls);bad.review_session_id=row.before.review_session_id
      assert.equal(api.isDraftUpdate(bad,row.before,row.section,row.finding_id),false)
    })
    for (const mutation of ['foreign_fact','foreign_law','raw_reply','promotion','unconditional','unknown_field']) await check(row.section+' rejects '+mutation, () => {
      const bad=copy(row.result), attempt=bad.model_rationales.attempts[0]
      if(mutation==='foreign_fact')attempt.body.fact_ids.push('other:fact')
      if(mutation==='foreign_law')attempt.body.argument_ids.push('other:law')
      if(mutation==='raw_reply')attempt.raw_reply='{}'
      if(mutation==='promotion')bad.model_rationales.semantic_validation=true
      if(mutation==='unconditional')attempt.body.rule_application='Bu işlem mevzuata aykırıdır ve başka bir belge incelemesine gerek bulunmamaktadır.'
      if(mutation==='unknown_field')attempt.body.verdict='guilty'
      assert.equal(api.isModelRationales(bad.model_rationales,bad),false)
      assert.equal(isReviewResult(bad),false)
    })
    await check(row.section+' validates inner digests even when outer export is recreated', async () => {
      const bad=copy(row.case);bad.snapshot.result.model_rationales.bundle_sha256='0'.repeat(64)
      await assert.rejects(()=>review.makeLocalReviewPacket(bad,'reasoning_review'))
    })
  }
  console.log(`PASS ${checks.length} model-rationale contracts across ${rows.length} domains`)
}
main().catch(e=>{console.error(e);process.exitCode=1})
