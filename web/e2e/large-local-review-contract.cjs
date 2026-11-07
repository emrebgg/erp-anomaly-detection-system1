// Preserve real accepted receipts; simulate only a subsequent unavailable-provider
// attempt (zero model calls), then exercise full human-review export/import.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),ts=require('typescript')
const {spawnSync}=require('node:child_process'),root=path.resolve(__dirname,'../..'),cache=new Map()
function library(name){if(cache.has(name))return cache.get(name);const code=ts.transpileModule(fs.readFileSync(path.join(root,'web/src/lib',name+'.ts'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;const module={exports:{}};cache.set(name,module.exports);new Function('require','module','exports',code)(id=>{assert.match(id,/^@\/lib\/[a-z-]+$/);return library(id.slice(6))},module,module.exports);return module.exports}
async function main(){
  assert.ok(process.argv[2],'Pass a synthetic accepted all-finding saved-case.json')
  const file=path.resolve(process.argv[2])
  const generated=spawnSync(path.join(root,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python'),['-',file],{cwd:root,encoding:'utf8',timeout:120000,maxBuffer:16*1024*1024,input:`
import json,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
import procurement_desktop.app as app
from payables_system2.client import ProviderError
class Unavailable:
 def __init__(self,settings):pass
 def verify_free(self):raise ProviderError('ConnectError')
 def close(self):pass
app.local_model_client=Unavailable
case=json.loads(Path(sys.argv[1]).read_text(encoding='utf8'))
assert case['title'].startswith('SYNTHETIC')
with TemporaryDirectory(prefix='large-local-review-') as folder:
 with TestClient(app.create_app(folder=Path(folder))) as c:
  old=case['snapshot']['result'];token=c.app.state.sessions.put(case['snapshot'])
  response=c.post('/api/operator/rag-rationales',json={'session_id':token,'expected_analysis_sha256':old['analysis_sha256'],'expected_rag_rationales_sha256':old['rag_rationales']['bundle_sha256'],'finding_id':old['rag_rationales']['attempts'][0]['finding_id']})
  assert response.status_code==200,response.text
  value=response.json();assert value['rag_rationales']['attempts'][-1]['attempts']==0
  saved=c.post('/api/operator/cases',json={'session_id':value['review_session_id'],'expected_analysis_sha256':value['analysis_sha256'],'expected_process_sha256':value['process_review']['review_sha256'],'expected_process_rag_sha256':value['process_rag_rationales']['bundle_sha256'],'expected_rag_rationales_sha256':value['rag_rationales']['bundle_sha256'],'title':'SYNTHETIC full explanation plus unavailable retry'})
  assert saved.status_code==200,saved.text
  print(json.dumps(saved.json()['case']))
`})
  assert.equal(generated.status,0,generated.stderr||generated.error?.message)
  const data=JSON.parse(generated.stdout),api=library('local-review-packet')
  const packet=await api.makeLocalReviewPacket(data,'reasoning_review'),text=api.localReviewJSON(packet)
  assert.ok(Buffer.byteLength(text)>2*1024*1024,'Regression fixture must cross the former 2 MiB boundary')
  await api.validateLocalReviewPacket(library('procurement-expert-review').parseExpertJSON(text,api.MAX_REVIEW_BYTES),data)
  assert.equal(packet.analysis.result.rag_rationales.attempts.at(-1).status,'provider_unavailable')
  assert.equal(library('review-progress').reviewProgress(packet.analysis.result).drafted,7)
  assert.throws(()=>library('procurement-expert-review').parseExpertJSON(text),/2 MiB/,'Legacy research budget remains 2 MiB')
  const parse=library('procurement-expert-review').parseExpertJSON
  assert.throws(()=>parse('"'+'a'.repeat(api.MAX_REVIEW_BYTES)+'"',api.MAX_REVIEW_BYTES),/8 MiB/)
  assert.throws(()=>parse('{"key":1,"\\u006bey":2}',api.MAX_REVIEW_BYTES),/yinelenen/)
  assert.throws(()=>parse('1e999',api.MAX_REVIEW_BYTES),/sonlu/)
  assert.throws(()=>parse('['.repeat(50)+'0'+']'.repeat(50),api.MAX_REVIEW_BYTES),/sınırı/)
  assert.throws(()=>parse('{}',64*1024*1024),/sınırı geçersiz/)
  if(process.argv[3]){const output=path.resolve(process.argv[3]);fs.mkdirSync(output,{recursive:true});fs.writeFileSync(path.join(output,'review-packet.json'),text)}
  console.log(JSON.stringify({passed:true,full_packet_bytes:Buffer.byteLength(text),accepted_drafts:7,failed_retry_preserved:true,new_model_calls:0}))
}
main().catch(e=>{console.error(e);process.exitCode=1})
