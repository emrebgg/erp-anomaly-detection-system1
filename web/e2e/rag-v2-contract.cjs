// Python receipts must survive browser hashing; annotations are synthetic.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),ts=require('typescript'),{spawnSync}=require('node:child_process')
const root=path.resolve(__dirname,'../..'),cache=new Map()
function library(name){if(cache.has(name))return cache.get(name);const code=ts.transpileModule(fs.readFileSync(path.join(root,'web/src/lib',name+'.ts'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,module={exports:{}};cache.set(name,module.exports);new Function('require','module','exports',code)(id=>{assert.match(id,/^@\/lib\/[a-z-]+$/);return library(id.slice(6))},module,module.exports);return module.exports}
const python=String.raw`
import json
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_process.core import analyze as process_analyze
from procurement_process.schemas import ProcessOptions
from procurement_process.examples import demo
from procurement_rag import rationales_v2,process_rationales,retrieval,retrieval_v2
from procurement_rag.service import retrieve_sources
from tests.test_procurement_rag_rationales import FakeClient as RecordClient
from tests.test_procurement_process_rag import FakeClient as ProcessClient,target
corpus=Corpus();body=ReviewRequest.model_validate(target());result=analyze(body,corpus=corpus)
result['process_review']=process_analyze(body,ProcessOptions.model_validate(demo()['options']),result['analysis_sha256'])
fid=result['findings'][0]['id'];result['rag_rationales']=rationales_v2.append(result,rationales_v2.generate(result,fid,RecordClient,corpus=corpus),corpus)
fid=next(f['id'] for f in result['process_review']['findings'] if f['origin']=='workflow_rule' and f['status']=='review_candidate')
result['process_rag_rationales']=process_rationales.append(result,process_rationales.generate(result,fid,ProcessClient,corpus=corpus),corpus)
request=retrieval.RetrievalRequest(query='doğrudan teminle yapılabilecek mal alımının parasal üst sınırı hangi tutar',context=body.context,transaction_date='2026-10-30',operation='direct_22d',limit=3)
print(json.dumps({'result':result,'v1':retrieval.retrieve(request,corpus),'v2':retrieval_v2.retrieve(request,corpus),'standalone':retrieve_sources(request)},ensure_ascii=True))
`
async function main(){
 const child=spawnSync(path.join(root,'.venv/Scripts/python.exe'),['-c',python],{cwd:root,encoding:'utf8',timeout:90000});assert.equal(child.status,0,child.stderr)
 const fixture=JSON.parse(child.stdout),{result}=fixture,{verifyRetrieval,verifyStandaloneRetrieval}=library('procurement-rag'),rag=library('rag-rationales'),procRag=library('process-rag'),{canonicalDraftJSON}=library('model-rationales')
 const contentDigest=async value=>Buffer.from(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonicalDraftJSON(value)))).toString('hex')
 await rag.verifyRagDigests(result.rag_rationales,result);await procRag.verifyProcessRag(result)
 for(const v of [fixture.v1,fixture.v2])await verifyRetrieval(v,v.request,result.source_verification.registry_sha256,result.sources)
 assert.ok(fixture.v2.matches.some(s=>s.source_id==='TR-LIMIT-22D'));assert.ok(!fixture.v1.matches.some(s=>s.source_id==='TR-LIMIT-22D'))
 const copy=v=>structuredClone(v),rehash=async(v,key)=>{const {[key]:_old,...body}=v;v[key]=await contentDigest(body)}
 for(const mutation of [v=>v.version='unknown',v=>v.method='bm25_words',v=>v.normalization.field_weights.title=999,v=>v.normalization.extra=true]){
  const bad=copy(fixture.v2);mutation(bad);await rehash(bad,'retrieval_sha256');await assert.rejects(()=>verifyRetrieval(bad,bad.request,result.source_verification.registry_sha256,result.sources))
 }
 await verifyStandaloneRetrieval(fixture.standalone,fixture.standalone.request,result.source_verification.registry_sha256,result.sources)
 for(const value of [undefined,'a'.repeat(64)]){const bad=copy(fixture.standalone);if(value===undefined)delete bad.normalizer_sha256;else bad.normalizer_sha256=value;await rehash(bad,'retrieval_sha256');await assert.rejects(()=>verifyStandaloneRetrieval(bad,bad.request,result.source_verification.registry_sha256,result.sources),/Türkçe bileşenin/)}
 const mixed=copy(result.rag_rationales);mixed.attempts[0].packet.retrievals[0].version='procurement_rag_retrieval_v1';await rehash(mixed.attempts[0].packet.retrievals[0],'retrieval_sha256');mixed.attempts[0].packet_sha256=await contentDigest(mixed.attempts[0].packet);await rehash(mixed,'bundle_sha256');await assert.rejects(()=>rag.verifyRagDigests(mixed,result))
 const changed=copy(result),row=changed.process_rag_rationales.attempts[0],old=row.packet.retrievals[0];row.packet.retrievals[0]=copy(fixture.v2);row.packet.retrievals[0].request=old.request;await rehash(row.packet.retrievals[0],'retrieval_sha256');row.packet_sha256=await contentDigest(row.packet);await rehash(changed.process_rag_rationales,'bundle_sha256');await assert.rejects(()=>procRag.verifyProcessRag(changed),/arama sürümü/)
 const historic=JSON.parse(fs.readFileSync(path.join(root,'docs/benchmarks/procurement_full_flow_v1/saved-case.json'),'utf8')).snapshot.result;await rag.verifyRagDigests(historic.rag_rationales,historic);await procRag.verifyProcessRag(historic)
 const summary={passed:true,python_browser_hash_parity:true,v1_receipts_preserved:true,v2_record_and_v1_process_receipts:true,rehashed_invalid_configs_rejected:4,mixed_policy_rejected:true,recovered_limit_source:true,standalone_normalizer_bytes_verified:true,model_calls:0,synthetic:true}
 if(process.argv[2])fs.writeFileSync(path.resolve(process.argv[2]),JSON.stringify(summary,null,2)+'\n')
 console.log(JSON.stringify(summary))
}
main().catch(e=>{console.error(e);process.exitCode=1})
