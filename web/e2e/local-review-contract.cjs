// Exercise the real browser library with original isolated saved-case artifacts.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const ts = require('typescript')
const root = path.resolve(__dirname, '../../output/goal-review-acceptance')
const cache = new Map()
function library(name) {
  const file = path.resolve(__dirname, `../src/lib/${name}.ts`)
  if (cache.has(file)) return cache.get(file)
  const compiled = ts.transpileModule(fs.readFileSync(file,'utf8'),{ compilerOptions:{ module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022 } }).outputText
  const module = {exports:{}}; cache.set(file,module.exports)
  new Function('require','module','exports',compiled)(id => { assert.match(id,/^@\/lib\/[a-z-]+$/); return library(id.slice('@/lib/'.length)) },module,module.exports)
  return module.exports
}
async function main() {
  const api = library('local-review-packet'), { contentDigest } = library('procurement-expert-packet'), { parseExpertJSON } = library('procurement-expert-review')
  const { isCaseDetail } = library('local-workspace')
  const cases = JSON.parse(fs.readFileSync(path.join(root,'saved-cases.json'),'utf8'))
  const checks = []
  const check = async (name,fn) => { await fn(); checks.push(name) }
  const forbidden = new Set(['controls','findings','facts','explanation','legal_reasoning','model_review','tender_review','contract_review','payment_review','budget_review','generation','selection','selection_origin'])
  const inspect = value => { if (!value || typeof value !== 'object') return; for (const [k,v] of Object.entries(value)) { assert.ok(!forbidden.has(k),'Blind export leaks '+k); inspect(v) } }
  const pairs = []
  for (const data of cases) {
    assert.ok(isCaseDetail(data),data.id)
    const before = JSON.stringify(data)
    const full = await api.makeLocalReviewPacket(data,'reasoning_review'), blind = await api.makeLocalReviewPacket(data,'records_only')
    pairs.push({ data,full,blind })
    await check(data.id+':full_original_roundtrip',async()=>assert.deepEqual(await api.validateLocalReviewPacket(parseExpertJSON(api.localReviewJSON(full)),data),full))
    await check(data.id+':blind_original_roundtrip',async()=>{
      assert.deepEqual(await api.validateLocalReviewPacket(blind,data),blind)
      assert.equal(blind.analysis,undefined); assert.equal(blind.review.findings.length,0); inspect(blind.evidence)
    })
    await check(data.id+':entire_result_preserved',async()=>{
      assert.deepEqual(full.analysis.result,data.snapshot.result)
      assert.equal(full.evidence.case_reference.snapshot_sha256,data.snapshot_sha256)
      assert.equal(full.analysis.result_content_sha256,await contentDigest(data.snapshot.result))
      assert.equal(JSON.stringify(data),before)
    })
    await check(data.id+':blank_ratings_and_no_promotion',async()=>{
      assert.equal(api.localReviewProgress(full).completed,0)
      assert.deepEqual(full.review.reviewer,{name:null,qualification:null,reviewed_on:null})
      for (const assessment of [full.review.case_assessment,...full.review.findings]) for (const k of ['operational_signal','legal_relevance','grounded_explanation','model_selection','notes']) assert.equal(assessment[k],null)
      assert.equal(full.expert_validated,false); assert.equal(full.legal_accuracy,null); assert.equal(full.real_precision,null)
      assert.equal(full.source_authenticated,false)
    })
    await check(data.id+':availability_tracks_each_entry',async()=>{
      for (const target of full.analysis.targets) {
        const raw = target.domain === 'main' ? data.snapshot.result.legal_reasoning : data.snapshot.result[target.domain+'_review']
        const selected = raw?.generation ? raw.entries.find(e=>e.finding_id===target.original_id).selection_origin === 'llm' : raw?.mode === 'llm_selection'
        if (raw?.generation) assert.equal(target.model_selection_available,selected,target.id)
        if (target.domain === 'payment' && selected) assert.equal(target.model_role,'follow_up_only')
      }
    })
  }
  const example = pairs.find(p=>p.full.analysis.targets.some(t=>t.domain === 'budget' && t.model_selection_available))
  assert.ok(example,'Requires original real local-model annual-budget fixture')
  const {full,blind,data} = example
  async function rejected(name,packet,original=data) { await check(name,async()=>assert.rejects(()=>api.validateLocalReviewPacket(packet,original))) }
  const mutate = async(name,edit,rehash=false,original=data)=>{
    const v=structuredClone(full);edit(v)
    if(rehash){if(v.analysis)v.analysis.result_content_sha256=await contentDigest(v.analysis.result);v.integrity.protected_sha256=await contentDigest({mode:v.mode,evidence:v.evidence,...(v.analysis?{analysis:v.analysis}:{})})}
    await rejected(name,v,original)
  }
  await mutate('promoted_expert_flag',v=>v.expert_validated=true)
  await mutate('promoted_accuracy',v=>v.legal_accuracy=1)
  await mutate('unknown_root_field',v=>v.unknown=true)
  await mutate('source_change_without_rehash',v=>v.evidence.reference_materials[0].title='changed')
  await mutate('rehashed_source_change_against_original',v=>v.evidence.reference_materials[0].material.url='https://example.gov.tr/changed',true)
  await mutate('rehashed_input_change_against_original',v=>{v.evidence.submitted_inputs.main.context.audit_date='2026-11-02';v.evidence.context.audit_date='2026-11-02'},true)
  await mutate('rehashed_model_selection_change',v=>{v.analysis.result.budget_review.entries[0].selection.argument_ids=[]},true)
  await mutate('target_model_provenance_change',v=>v.analysis.targets[0].model_role='follow_up_only',true)
  await mutate('wrong_saved_case',v=>v.evidence.case_reference.saved_case_id=pairs[0].data.id,true)
  await mutate('missing_human_section',v=>v.review.findings.pop())
  await mutate('duplicate_human_section',v=>v.review.findings.push(structuredClone(v.review.findings[0])))
  await mutate('unknown_record_reference',v=>v.review.case_assessment.record_ids=['other:record'])
  await mutate('unknown_source_reference',v=>v.review.case_assessment.source_ids=['other:source'])
  await mutate('future_review_day',v=>v.review.reviewer.reviewed_on='2100-01-01')
  await mutate('invalid_calendar_day',v=>v.review.reviewer.reviewed_on='2026-02-30')
  await mutate('automatic_adjudication',v=>v.review.adjudication={approved:true})
  await mutate('long_notes',v=>v.review.case_assessment.notes='x'.repeat(4001))
  await check('human_notes_roundtrip_changes_no_protected_data',async()=>{
    const v=structuredClone(full);v.review.reviewer={name:'Yapay test girdisi',qualification:'Gerçek uzman değil',reviewed_on:'2026-11-04'}
    for(const section of [v.review.case_assessment,...v.review.findings]){section.operational_signal='uncertain';section.legal_relevance='uncertain';section.grounded_explanation='not_assessed';section.model_selection='not_assessed';section.notes='Yalnız arayüz test girdisi; gerçek uzman görüşü değildir.'}
    assert.deepEqual((await api.validateLocalReviewPacket(v,data)).review,v.review)
    assert.equal(v.integrity.protected_sha256,full.integrity.protected_sha256)
    assert.equal(api.localReviewProgress(v).fields_complete,true)
    assert.equal(v.expert_validated,false)
  })
  await check('blind_cannot_rate_hidden_model_or_explanation',async()=>{
    for(const key of ['model_selection','grounded_explanation']){const v=structuredClone(blind);v.review.case_assessment[key]='correct';await assert.rejects(()=>api.validateLocalReviewPacket(v,data))}
  })
  await check('human_can_cite_outside_source_pool_without_promoting_it',async()=>{
    const v=structuredClone(blind);v.review.reviewer={name:'Yapay test',qualification:'Gerçek uzman değil',reviewed_on:'2026-11-04'}
    Object.assign(v.review.case_assessment,{operational_signal:'uncertain',legal_relevance:'supported',notes:'Yapay harici atıf denemesi.',external_references:['Paket dışında bildirilen belge / hüküm; test amaçlıdır.']})
    await api.validateLocalReviewPacket(v,data);assert.equal(api.localReviewProgress(v).fields_complete,true)
    assert.deepEqual(v.evidence.reference_materials,blind.evidence.reference_materials);assert.equal(v.expert_validated,false)
    v.review.case_assessment.external_references=['x'.repeat(501)];await assert.rejects(()=>api.validateLocalReviewPacket(v,data))
  })
  await check('fallback_entries_cannot_rate_model_selection',async()=>{
    const partial=pairs.find(p=>p.full.analysis.targets.some(t=>t.model_selection_available)&&p.full.analysis.targets.some(t=>!t.model_selection_available))
    assert.ok(partial,'Original partial model artifact required')
    const v=structuredClone(partial.full), target=v.analysis.targets.find(t=>!t.model_selection_available)
    v.review.findings.find(f=>f.target_id===target.id).model_selection='correct'
    await assert.rejects(()=>api.validateLocalReviewPacket(v,partial.data))
    const good=v.analysis.targets.find(t=>t.model_selection_available)
    v.review.findings.find(f=>f.target_id===target.id).model_selection='not_available'
    v.review.findings.find(f=>f.target_id===good.id).model_selection='correct'
    await api.validateLocalReviewPacket(v,partial.data)
  })
  await check('no_signal_case_can_have_case_level_missed_signal_feedback',async()=>{
    const normal=pairs.find(p=>p.full.analysis.targets.length===0);assert.ok(normal)
    const v=structuredClone(normal.full);v.review.case_assessment.operational_signal='supported';v.review.case_assessment.notes='Yapay kaçırılan işaret görüşü; gerçek etiket değil.'
    await api.validateLocalReviewPacket(v,normal.data);assert.equal(v.review.findings.length,0)
  })
  await check('unbound_file_checks_internal_integrity_without_authenticating_author',async()=>{const v=await api.validateLocalReviewPacket(full);assert.equal(v.source_authenticated,false);assert.equal(v.reviewer_identity_verified,false)})
  await check('deleted_case_clears_matching_memory_review_only',async()=>{
    const {forgetDeletedDraft}=library('local-workspace')
    api.keepReviewSession({packet:full,expectedCase:data,dirty:true})
    forgetDeletedDraft(pairs.find(p=>p.data.id!==data.id).data.id);assert.ok(api.getReviewSession())
    forgetDeletedDraft(data.id);assert.equal(api.getReviewSession(),undefined)
  })
  await check('duplicate_and_escaped_duplicate_keys',async()=>{for(const t of ['{"mode":"records_only","mode":"reasoning_review"}','{"mode":1,"\\u006dode":2}'])assert.throws(()=>parseExpertJSON(t))})
  await check('malformed_numbers_depth_and_size_rejected',async()=>{
    for(const t of ['{"x":NaN}','{"x":1e999}','{}{}','['.repeat(49)+'0'+']'.repeat(49),'"'+ 'x'.repeat(api.MAX_REVIEW_BYTES)+'"'])assert.throws(()=>parseExpertJSON(t))
    await assert.rejects(()=>api.readLocalReviewPacket({size:api.MAX_REVIEW_BYTES+1,text:async()=>{throw Error('Must reject before read')}}))
  })
  fs.writeFileSync(path.join(root,'contract-result.json'),JSON.stringify({passed:true,checks:checks.length,names:checks,saved_cases:cases.length,domains:[...new Set(pairs.flatMap(p=>p.full.analysis.targets.map(t=>t.domain)))],new_model_calls:0,real_expert_ratings:0,legal_accuracy:null,simulated_model_metadata:false},null,2))
  console.log(`PASS ${checks.length} review-packet checks across ${cases.length} original saved cases`)
}
main().catch(e=>{fs.writeFileSync(path.join(root,'contract-failure.txt'),String(e.stack||e));console.error(e);process.exitCode=1})
