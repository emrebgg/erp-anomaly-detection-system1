// Synthetic annotations test comparison arithmetic, never expert/legal accuracy.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),ts=require('typescript'),{spawnSync}=require('node:child_process')
const root=path.resolve(__dirname,'../..'),cache=new Map()
function library(name){if(cache.has(name))return cache.get(name);const code=ts.transpileModule(fs.readFileSync(path.join(root,'web/src/lib',name+'.ts'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,module={exports:{}};cache.set(name,module.exports);new Function('require','module','exports',code)(id=>{assert.match(id,/^@\/lib\/[a-z-]+$/);return library(id.slice(6))},module,module.exports);return module.exports}
const copy=v=>structuredClone(v)
async function main(){
 const packet=JSON.parse(fs.readFileSync(process.argv[3] ? path.resolve(process.argv[3]) : path.join(root,'docs/benchmarks/procurement_full_flow_v1/reasoning_review.json'),'utf8'))
 const api=library('local-review-comparison'),review=library('local-review-packet'),{contentDigest}=library('procurement-expert-packet')
 const a=copy(packet),b=copy(packet),day=library('procurement-expert-review').istanbulToday()
 a.review.reviewer={name:'TEST İlk İncelemeci',qualification:'Sentetik test; uzman değil',reviewed_on:day}
 b.review.reviewer={name:'TEST İkinci İncelemeci',qualification:'Sentetik test; uzman değil',reviewed_on:day}
 for(const p of [a,b]){p.review.case_assessment.operational_signal='supported';p.review.case_assessment.notes='TEST dosyanın geneli metriklere eklenmez';p.review.findings[0].operational_signal='supported';p.review.findings[1].operational_signal='supported';p.review.findings[2].operational_signal='uncertain';p.review.findings[0].legal_relevance='out_of_scope';p.review.findings[0].model_draft='not_assessed'}
 b.review.findings[1].operational_signal='not_supported'
 a.review.findings[1].model_draft='correct';b.review.findings[1].model_draft='partially_correct'
 a.review.findings[0].record_ids=[packet.evidence.records[0].id,packet.evidence.records[1].id]
 b.review.findings[0].record_ids=[...a.review.findings[0].record_ids].reverse()
 b.review.findings[1].source_ids=[packet.evidence.reference_materials[0].id]
 b.review.findings[1].external_references=['TEST dış dayanak; doğrulanmış kaynak değil']
 const originalA=copy(a),originalB=copy(b),r=await api.compareLocalReviews(a,b)
 assert.deepEqual(r.metrics.operational_signal,{eligible:7,paired:2,agree:1,disagree:1,unresolved:5,not_applicable:0,observed_agreement:0.5})
 assert.equal(r.case_assessment.ratings.operational_signal.state,'agree');assert.equal(r.case_assessment_in_metrics,false)
 assert.equal(r.findings[2].ratings.operational_signal.state,'unresolved')
 assert.equal(r.findings[0].ratings.legal_relevance.state,'unresolved')
 assert.equal(r.metrics.legal_relevance.observed_agreement,null)
 assert.equal(r.metrics.model_draft.disagree,1);assert.equal(r.metrics.model_draft.unresolved,6)
 assert.equal(r.metrics.model_selection.not_applicable,7);assert.equal(r.metrics.model_selection.observed_agreement,null)
 assert.equal(r.findings[0].differing_record_ids,false);assert.equal(r.findings[1].differing_source_ids,true);assert.equal(r.findings[1].differing_external_references,true)
 assert.deepEqual(a,originalA);assert.deepEqual(b,originalB)
 assert.deepEqual((await api.compareLocalReviews(b,a)).metrics,r.metrics)
 for(const flag of ['expert_validated','reviewer_identity_verified','selection_is_independent','source_authenticated','calls_llm','server_persisted'])assert.equal(r[flag],false)
 for(const flag of ['adjudication','legal_accuracy','real_precision','real_recall'])assert.equal(r[flag],null)
 assert.equal(r.inputs[0].packet_sha256,await contentDigest(a));assert.equal(r.inputs[1].packet_sha256,await contentDigest(b))
 const {comparison_sha256,...body}=r;assert.equal(comparison_sha256,await contentDigest(body));assert.deepEqual(JSON.parse(api.comparisonJSON(r)),r)
 for(const name of [' TEST   İLK İNCELEMECİ ','TEST İlk İncelemeci']){const same=copy(b);same.review.reviewer.name=name;await assert.rejects(()=>api.compareLocalReviews(a,same),/farklı incelemeci/)}
 for(const field of ['name','qualification','reviewed_on']){const missing=copy(b);missing.review.reviewer[field]=null;await assert.rejects(()=>api.compareLocalReviews(a,missing),/doldurulmalı/)}
 const blank=copy(packet);await assert.rejects(()=>api.compareLocalReviews(a,blank),/doldurulmalı/)
 const other=copy(b);other.evidence.case_reference.saved_case_id='12345678-1234-4234-8234-123456789abc';other.integrity.protected_sha256=await contentDigest({mode:other.mode,evidence:other.evidence,analysis:other.analysis});await review.validateLocalReviewPacket(other);await assert.rejects(()=>api.compareLocalReviews(a,other),/aynı kayıtlı incelemenin/)
 const damaged=copy(b);damaged.analysis.result.process_rag_rationales.attempts[0].output.case_summary='TEST changed';await assert.rejects(()=>api.compareLocalReviews(a,damaged))
 const foreign=copy(b);foreign.review.findings[0].record_ids=['foreign'];await assert.rejects(()=>api.compareLocalReviews(a,foreign),/atıfları/)
 const saved=JSON.parse(fs.readFileSync(process.argv[4] ? path.resolve(process.argv[4]) : path.join(root,'docs/benchmarks/procurement_full_flow_v1/saved-case.json'),'utf8')),blind=await review.makeLocalReviewPacket(saved,'records_only')
 const blindA=copy(blind),blindB=copy(blind);blindA.review.reviewer=a.review.reviewer;blindB.review.reviewer=b.review.reviewer
 blindA.review.case_assessment.operational_signal='supported';blindB.review.case_assessment.operational_signal='not_supported'
 await assert.rejects(()=>api.compareLocalReviews(a,blindB),/görünümü aynı/)
 const blindResult=await api.compareLocalReviews(blindA,blindB);assert.equal(blindResult.findings.length,0);assert.equal(blindResult.case_assessment.ratings.operational_signal.state,'disagree');assert.equal(blindResult.metrics.operational_signal.paired,0)
 if(process.argv[2]){
  const output=path.resolve(process.argv[2]);fs.mkdirSync(output,{recursive:true});for(const [name,value] of Object.entries({first:a,second:b,blind:blindB,'blind-first':blindA,foreign:other,report:r}))fs.writeFileSync(path.join(output,name+'.json'),JSON.stringify(value,null,2))
  const verify=name=>spawnSync(process.execPath,[path.join(__dirname,'verify-review-comparison.cjs'),path.join(output,'first.json'),path.join(output,'second.json'),path.join(output,name+'.json')],{encoding:'utf8',timeout:60000})
  const valid=verify('report');assert.equal(valid.status,0,valid.stderr)
  const modified=copy(r);modified.metrics.operational_signal.agree=2;const {comparison_sha256:_old,...changed}=modified;modified.comparison_sha256=await contentDigest(changed);fs.writeFileSync(path.join(output,'altered-report.json'),JSON.stringify(modified,null,2));assert.notEqual(verify('altered-report').status,0,'Rehashed wrong metrics must fail against original packets')
 }
 console.log(JSON.stringify({passed:true,findings:7,paired_signals:2,signal_agreement:0.5,unresolved:5,blind_no_finding_metrics:true,synthetic:true,expert_validated:false}))
}
main().catch(e=>{console.error(e);process.exitCode=1})
