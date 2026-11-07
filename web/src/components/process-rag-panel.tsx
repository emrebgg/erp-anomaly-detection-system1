import {useEffect,useId,useRef,useState} from 'react'
import {Download,Sparkles} from 'lucide-react'
import {Button} from '@/components/ui/button'
import {jsonRequest,localRequest,type ExecutionPreference} from '@/lib/local-workspace'
import {isReviewResult,type ReviewResult} from '@/lib/procurement-legal'
import {getProcessReview,PROCESS_ORIGINS} from '@/lib/process-review'
import {getProcessRag,isProcessRagUpdate,latestProcessRag,verifyProcessRag,type ProcessRagBundle} from '@/lib/process-rag'

export function ProcessRagPanel({result,onUpdated,executionPreference}:{result:ReviewResult;onUpdated?:(next:ReviewResult)=>void;executionPreference?:ExecutionPreference}){
  const review=getProcessReview(result),bundle=getProcessRag(result)
  const [selected,setSelected]=useState(bundle?.attempts.at(-1)?.finding_id??review?.findings.find(f=>f.status==='review_candidate')?.id??review?.findings[0]?.id??'')
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[localMemorySaver,setLocalMemorySaver]=useState(false)
  const memorySaver=executionPreference?.memorySaver??localMemorySaver,setMemorySaver=executionPreference?.onChange??setLocalMemorySaver
  const [verified,setVerified]=useState<ProcessRagBundle>(),pending=useRef<AbortController|null>(null),id=useId()
  useEffect(()=>()=>pending.current?.abort(),[])
  useEffect(()=>{let alive=true;if(bundle)void verifyProcessRag(result).then(v=>{if(alive)setVerified(v)}).catch(e=>{if(alive)setError(e instanceof Error?e.message:'Süreç açıklaması doğrulanamadı.')});return()=>{alive=false}},[bundle,result])
  async function generate(){
    if(!review||!onUpdated||!result.review_session_id||busy||!selected)return
    const controller=new AbortController();pending.current=controller;setBusy(true);setError('')
    try{
      const next=await localRequest<unknown>('/api/operator/process-rag-rationales',{...jsonRequest('POST',{
        session_id:result.review_session_id,expected_analysis_sha256:result.analysis_sha256,expected_process_sha256:review.review_sha256,
        expected_process_rag_sha256:bundle?.bundle_sha256,finding_id:selected,profile:memorySaver?'memory_saver':'standard'}),signal:controller.signal})
      if(controller.signal.aborted)return
      if(!isReviewResult(next)||!isProcessRagUpdate(next,result,selected))throw Error('Süreç açıklaması görüntülenen bulguyla eşleşmedi.')
      await verifyProcessRag(next);if(!controller.signal.aborted)onUpdated(next)
    }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:'Süreç açıklaması hazırlanamadı.')}finally{if(!controller.signal.aborted)setBusy(false)}
  }
  function download(){if(!bundle||verified!==bundle)return;const url=URL.createObjectURL(new Blob([JSON.stringify(bundle,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='surec-llm-rag-kaydi.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
  if(!review?.findings.length)return null
  return <section className="space-y-4 rounded-xl border bg-card p-5 sm:p-6" data-testid="process-rag-panel"><h2 className="flex items-center gap-2 font-semibold"><Sparkles className="size-4" aria-hidden/>Süreç bulgusunun LLM açıklaması</h2><p className="text-sm leading-7 text-muted-foreground">Model, süreç kayıtlarını ve hesaplanan ölçüleri açıklar. RAG ile getirilen hüküm bu bulguya, kuruma ve bütün olay tarihlerine uygunsa koşullu bağlantı kurulabilir. Hukuki dayanak bulunamazsa yalnız işlem kanıtları açıklanır; bu sınır ayrıca gösterilir. Model, gözlemin nedenini veya ihlal olduğunu kanıtlamaz.</p>
    {onUpdated&&result.review_session_id&&<div className="space-y-3"><label htmlFor={id} className="block text-sm">Açıklanacak süreç bulgusu</label><select id={id} className="w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm" value={selected} disabled={busy} onChange={e=>setSelected(e.target.value)}>{review.findings.map(f=><option key={f.id} value={f.id}>{PROCESS_ORIGINS[f.origin]} · {review.processes.find(p=>p.id===f.process_id)?.order_id} · {f.title}</option>)}</select><label className="flex gap-2 text-sm"><input type="checkbox" disabled={busy} checked={memorySaver} onChange={e=>setMemorySaver(e.target.checked)}/>Süreç açıklamasını düşük bellekle çalıştır</label><Button variant="outline" disabled={busy||(bundle?.attempts.length??0)>=16} onClick={generate}><Sparkles aria-hidden/>{busy?'Kanıtlar ve kaynaklar inceleniyor…':'Süreç bulgusunu LLM ile açıkla'}</Button></div>}
    {error&&<p role="alert" className="text-sm text-destructive">{error}</p>}
    {bundle&&verified===bundle&&<div className="space-y-4" data-testid="process-rag-output">{latestProcessRag(bundle).map(row=><article key={row.finding_id} className="space-y-3 rounded-lg border p-4"><h3 className="text-sm font-semibold">{review.findings.find(f=>f.id===row.finding_id)?.title}</h3><p className="break-words text-xs text-muted-foreground">Sipariş: {review.processes.find(p=>p.id===review.findings.find(f=>f.id===row.finding_id)?.process_id)?.order_id}</p><p className="rounded-lg bg-muted/50 p-3 text-sm leading-7" data-testid="process-rag-legal-status">{row.packet.reasoning_mode==='source_grounded'?'Seçili hüküm getirildi. Bütün koşullar asıl belgelerle ayrıca doğrulanmalı.':'Hukuki dayanak tamamlanmadı. Yalnız işlem kayıtları ve hesaplanan ölçüler açıklanır; mevzuat gerekçesi üretilmez.'}</p>
      {row.output?<><p className="text-sm leading-7">{row.output.case_summary}</p>{row.output.connections.map((c,index)=><div key={index}><p className="text-sm leading-7">{c.explanation}</p><p className="break-words text-xs text-muted-foreground">Olgular: {c.fact_ids.join(', ')} · Kaynaklar: {c.source_ids.join(', ')}</p></div>)}<p className="text-sm font-medium">Doğrulama konuları · modelin seçtikleri önce</p><ul className="list-disc space-y-1 pl-5 text-sm leading-7">{row.packet.questions?.toSorted((a,b)=>Number(!row.output!.question_ids.includes(a.id))-Number(!row.output!.question_ids.includes(b.id))).map(q=><li key={q.id}>{q.text}</li>)}</ul></>:<p className="text-sm leading-7">{row.status==='abstained'?'Kanıt boyutu veya işlem tarihleri açıklama için yeterli değil; modele gönderilmedi.':row.status==='provider_unavailable'?'Yerel modele erişilemedi; hesaplanan bulgu korunuyor.':'Model yanıtı kanıt ve metin denetiminden geçmedi; taslak kabul edilmedi.'}</p>}
      {row.packet.sources?.map(s=><div key={s.source_id} className="space-y-2 rounded-lg bg-muted/40 p-3"><p className="text-sm font-medium">{s.law} · {s.article}</p><p className="text-xs leading-6">Uygulama sınırı: {s.mapping_limit}</p><p className="text-xs leading-6">Olay tarihleri: {s.transaction_dates.join(', ')}</p>{s.excerpts.map(e=>{const document=result.source_verification.documents.find(d=>d.id===e.document_id&&d.verified&&d.sha256===e.document_sha256);return <div key={e.id}><blockquote className="break-words border-l-2 border-teal-700 pl-3 text-sm leading-7">{e.text}</blockquote>{document&&<a href={document.url} target="_blank" rel="noreferrer" className="text-xs underline">Resmî metni aç</a>}</div>})}</div>)}
      <details><summary className="cursor-pointer text-sm font-medium">Açıklamanın hesaplanan olguları</summary><div className="mt-3 space-y-2">{row.packet.facts?.map(f=><p key={f.id} className="break-words text-xs leading-6">{f.label}: {f.value}</p>)}</div></details>
      {bundle.attempts.filter(a=>a.finding_id===row.finding_id).at(-1)?.status!=='llm_draft'&&row.status==='llm_draft'&&<p className="text-xs text-muted-foreground">Son deneme başarısız; önceki kabul edilmiş taslak gösteriliyor.</p>}
    </article>)}<Button variant="outline" size="sm" onClick={download}><Download aria-hidden/>Süreç LLM ve RAG kaydını indir</Button><p className="text-xs leading-6 text-muted-foreground">İstek, ham yanıt, getirilen hükümler ve kanıt bağlantıları indirmede yer alır. Taslağı dosyanızda tutmak için incelemeyi kaydedin.</p></div>}
  </section>
}
