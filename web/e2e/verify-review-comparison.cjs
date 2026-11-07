// Rebuild a comparison from its two original annotated packets. No server/model.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),ts=require('typescript'),{createHash}=require('node:crypto')
const root=path.resolve(__dirname,'../..'),cache=new Map()
function library(name){if(cache.has(name))return cache.get(name);const code=ts.transpileModule(fs.readFileSync(path.join(root,'web/src/lib',name+'.ts'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText,module={exports:{}};cache.set(name,module.exports);new Function('require','module','exports',code)(id=>{assert.match(id,/^@\/lib\/[a-z-]+$/);return library(id.slice(6))},module,module.exports);return module.exports}
async function main(){
 assert.equal(process.argv.length,5,'Pass first.json second.json comparison.json')
 const parse=library('procurement-expert-review'),read=file=>{assert.ok(fs.statSync(file).size<=parse.MAX_LOCAL_REVIEW_BYTES,'File exceeds 8 MiB');return parse.parseExpertJSON(fs.readFileSync(file,'utf8'),parse.MAX_LOCAL_REVIEW_BYTES)}
 const [first,second,stored]=process.argv.slice(2).map(read),fresh=await library('local-review-comparison').compareLocalReviews(first,second)
 assert.equal(typeof stored.generated_at,'string');assert.equal(new Date(stored.generated_at).toISOString(),stored.generated_at)
 const {comparison_sha256:_oldDigest,...body}={...fresh,generated_at:stored.generated_at}
 const expected={...body,comparison_sha256:createHash('sha256').update(JSON.stringify(body)).digest('hex')}
 assert.deepEqual(stored,expected,'Comparison differs from its original packets or current comparison rules')
 console.log(JSON.stringify({passed:true,original_packets:2,findings:stored.findings.length,metrics_recomputed:true,input_digests_verified:true,comparison_digest_verified:true,model_calls:0,expert_validation:false}))
}
main().catch(e=>{console.error(e);process.exitCode=1})
