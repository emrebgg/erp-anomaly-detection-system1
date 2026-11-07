import {canonicalDraftJSON} from '@/lib/model-rationales'
import {getProcessReview} from '@/lib/process-review'
import type {ReviewResult} from '@/lib/procurement-legal'
import {verifyRetrieval,type RagMatch,type RagResult} from '@/lib/procurement-rag'
import type {RagAttempt} from '@/lib/rag-rationales'

export const PROCESS_RAG_VERSION='procurement_process_rag_v1'
const QUESTIONS=['ERP kayıt tarihleri fiilî işlem tarihleriyle ve asıl belgelerle eşleşiyor mu?',
  'Kısmi kabul, taksit, avans, aktarım gecikmesi veya farklı belge bağlantısı gözlemi açıklıyor mu?',
  'Bildirilen iş akışı ve kayıt geçmişinin tamlığı asıl belgelerle doğrulandı mı?',
  'Kurum, işlem rejimi ve ilgili hükmün bütün koşulları ayrıca doğrulandı mı?']
const LABELS:Record<string,string>={score:'ML sıra dışılık puanı; olasılık değildir',threshold:'Ayrı kalibrasyon inceleme eşiği; hukuki sınır değildir',days:'Gözlenen adımlar arası takvim günü',
  reference_quantile_days:'Geçmiş bekleme niceliği; hukuki süre değildir',first_before:'Bildirilen önceki aşamanın ilk kayıt günü',first_after:'Bildirilen sonraki aşamanın ilk kayıt günü',
  day_precision_only:'Yalnız takvim günü hassasiyeti',flag:'Model inceleme eşiği aşıldı',from_activity:'Başlangıç olayı',to_activity:'Sonraki olay'}
export type ProcessRagPacket={version:typeof PROCESS_RAG_VERSION;analysis_sha256:string;process_review_sha256:string;finding_id:string;abstention_reason:string|null;
  reasoning_mode?:'source_grounded'|'evidence_only';legal_basis_status?:string|null;transaction_dates?:string[];facts?:{id:string;label:string;value:string;event_ids:string[]}[];
  questions?:{id:string;text:string}[];sources?:(RagMatch&{transaction_dates:string[]})[];retrievals?:RagResult[];[key:string]:unknown}
export type ProcessRagAttempt=Omit<RagAttempt,'packet'>&{packet:ProcessRagPacket}
export type ProcessRagBundle={version:typeof PROCESS_RAG_VERSION;analysis_sha256:string;process_review_sha256:string;policy_sha256:string;bundle_sha256:string;
  attempts:ProcessRagAttempt[];legal_validation:false;semantic_validation:false;model_origin_authenticated:false}
const object=(v:unknown):v is Record<string,unknown>=>v!==null&&typeof v==='object'&&!Array.isArray(v)
const hash=(v:unknown):v is string=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v)
const same=(a:unknown,b:unknown)=>canonicalDraftJSON(a)===canonicalDraftJSON(b)
const text=(v:unknown):v is string=>typeof v==='string'&&!!v.length
const MODEL='gemma4:12b-it-q4_K_M'
function materials(result:ReviewResult,id:string){
  const review=getProcessReview(result),finding=review?.findings.find(f=>f.id===id),process=review?.processes.find(p=>p.id===finding?.process_id)
  if(!review||!finding||!process)return
  const dates=[...new Set(process.events.map(e=>e.date))].sort(),facts:NonNullable<ProcessRagPacket['facts']>=[]
  for(const key of Object.keys(finding.calculation).sort()){
    const value=finding.calculation[key];if(!(key in LABELS)||value===null)continue
    const score=key==='score'||key==='threshold'
    facts.push({id:`PF${facts.length+1}`,label:LABELS[key]+(score?' · dört ondalık gösterim':''),value:score?Number(value).toFixed(4):typeof value==='string'?value:canonicalDraftJSON(value),event_ids:finding.event_ids})
  }
  facts.push({id:`PF${facts.length+1}`,label:'Süreçte gözlenen olay adetleri; tekrar tek başına hata değildir',value:canonicalDraftJSON(process.activity_counts),event_ids:process.events.map(e=>e.id)})
  const mapped=finding.control==='acceptance_before_settlement'&&process.rule_eligible
  const query=[finding.title,mapped?'ödeme teslim kabul giderin gerçekleştirilmesi':finding.title,...facts.map(f=>f.label)].join(' ').slice(0,2000)
  return {review,finding,process,dates,facts,mapped,query}
}
export function getProcessRag(result:ReviewResult):ProcessRagBundle|undefined{
  const v=result.process_rag_rationales,review=getProcessReview(result)
  if(!review||!object(v)||v.version!==PROCESS_RAG_VERSION||v.analysis_sha256!==result.analysis_sha256||v.process_review_sha256!==review.review_sha256
    ||!hash(v.policy_sha256)||!hash(v.bundle_sha256)||v.legal_validation!==false||v.semantic_validation!==false||v.model_origin_authenticated!==false
    ||!Array.isArray(v.attempts)||!v.attempts.length||v.attempts.length>16)return
  for(const raw of v.attempts){
    if(!object(raw)||!text(raw.finding_id)||!object(raw.packet)||!hash(raw.packet_sha256)||!text(raw.generated_at)
      ||!['standard','memory_saver'].includes(String(raw.profile))||!['llm_draft','abstained','provider_unavailable','rejected'].includes(String(raw.status)))return
    const row=raw as unknown as ProcessRagAttempt,p=row.packet,m=materials(result,row.finding_id)
    if(!m||p.version!==PROCESS_RAG_VERSION||p.analysis_sha256!==result.analysis_sha256||p.process_review_sha256!==review.review_sha256||p.finding_id!==row.finding_id||p.legal_verdict_allowed!==false)return
    if(p.abstention_reason){
      if(row.status!=='abstained'||row.attempts!==0||row.request!==null||row.output!==null||row.failure_code!==p.abstention_reason)return
      continue
    }
    if(!same(p.context,result.context)||p.process_id!==m.process.id||p.origin!==m.finding.origin||p.control!==m.finding.control||p.finding_status!==m.finding.status
      ||p.finding_reason!==m.finding.reason||!same(p.calculation,m.finding.calculation)||!same(p.events,m.process.events)||!same(p.finding_event_ids,m.finding.event_ids)
      ||!same(p.process_features,m.process.features)||!same(p.model_exclusions,m.process.model_exclusions)||!same(p.transaction_dates,m.dates)||!same(p.facts,m.facts)
      ||!same(p.questions,QUESTIONS.map((text,index)=>({id:`Q${index+1}`,text})))||p.operation!==(m.mapped?'payment':'unknown')
      ||!same(p.allowed_source_ids,m.mapped?['TR-5018-33']:[])||p.statistical_threshold_is_legal_deadline!==false
      ||!Array.isArray(p.sources)||!Array.isArray(p.retrievals)||p.retrievals.length!==m.dates.length
      ||p.reasoning_mode!==(p.sources.length?'source_grounded':'evidence_only')||p.sources.some(s=>!object(s)||s.source_id!=='TR-5018-33'||!m.mapped||!Array.isArray(s.excerpts))
      ||(p.sources.length?p.legal_basis_status!==null:!['unmapped_process_signal','no_verified_retrieval','mixed_source_versions'].includes(String(p.legal_basis_status)))
      ||!row.request||row.request.model!==MODEL||!hash(row.request_sha256)||!Array.isArray(row.request.messages)||row.request.messages.length!==2)return
    const {retrievals:_retrievals,source_gate_rejections:_rejected,...sent}=p
    const system=row.request.messages[0],user=row.request.messages[1]
    if(!object(system)||system.role!=='system'||!text(system.content)||!object(user)||user.role!=='user'||user.content!==canonicalDraftJSON(sent))return
    if(row.status==='llm_draft'){
      if(row.attempts!==1||row.failure_code!==null||!row.output||!text(row.output.case_summary)||!Array.isArray(row.output.connections)||!Array.isArray(row.output.question_ids)
        ||!row.output.question_ids.length||!row.output.question_ids.every(id=>QUESTIONS.some((_,i)=>id===`Q${i+1}`))
        ||!row.model_identity||row.model_identity.provider!=='ollama'||row.model_identity.model!==MODEL||!hash(row.model_identity.model_digest)
        ||row.response?.model!==MODEL||row.response.done!==true||row.response.done_reason!=='stop'||!text(row.raw_reply)||!hash(row.reply_sha256))return
      try{if(!same(JSON.parse(row.raw_reply),row.output))return}catch{return}
      if(p.reasoning_mode==='evidence_only'&&row.output.connections.length!==0)return
      if(p.reasoning_mode==='source_grounded'&&!row.output.connections.length)return
      for(const c of row.output.connections){
        if(!object(c)||!text(c.explanation)||!Array.isArray(c.fact_ids)||!c.fact_ids.length||!c.fact_ids.every(id=>m.facts.some(f=>f.id===id))
          ||!Array.isArray(c.source_ids)||!c.source_ids.length||!c.source_ids.every(id=>p.sources!.some(s=>s.source_id===id)))return
      }
    }else if(row.output!==null||!text(row.failure_code)||![0,1].includes(row.attempts))return
  }
  return v as unknown as ProcessRagBundle
}
async function sha(value:string){const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value));return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('')}
export async function verifyProcessRag(result:ReviewResult){
  const v=getProcessRag(result);if(!v)throw Error('Süreç açıklaması kayıt ve model bulgusuyla eşleşmedi.')
  const {bundle_sha256,...body}=v;if(await sha(canonicalDraftJSON(body))!==bundle_sha256)throw Error('Süreç açıklamasının bütünlüğü doğrulanamadı.')
  for(const row of v.attempts){
    const p=row.packet,m=materials(result,row.finding_id)!
    if(await sha(canonicalDraftJSON(p))!==row.packet_sha256||row.request&&await sha(canonicalDraftJSON(row.request))!==row.request_sha256
      ||row.raw_reply!==null&&row.failure_code!=='response_size'&&await sha(row.raw_reply)!==row.reply_sha256)throw Error('Süreç açıklamasının istek veya yanıt kaydı değişmiş.')
    if(p.abstention_reason)continue
    for(const [index,retrieval] of p.retrievals!.entries()){
      if(retrieval.version!=='procurement_rag_retrieval_v1')throw Error('Süreç açıklamasının kaynak arama sürümü değişmiş.')
      await verifyRetrieval(retrieval,{query:m.query,context:result.context,transaction_date:m.dates[index],operation:m.mapped?'payment':'unknown',limit:5},result.source_verification.registry_sha256,result.sources)
    }
    const common=p.retrievals![0].matches.filter(s=>m.mapped&&s.source_id==='TR-5018-33'&&p.retrievals!.every(r=>r.matches.some(t=>t.source_id===s.source_id&&t.version_id===s.version_id)))
    if(!same(p.sources!.map(s=>s.source_id),common.map(s=>s.source_id)))throw Error('Süreç için seçilen hukuki dayanak değişmiş.')
    for(const source of p.sources!)if(!same(source.transaction_dates,m.dates)||!p.retrievals!.every(r=>r.matches.some(s=>s.source_id===source.source_id&&s.version_id===source.version_id&&same(s.excerpts,source.excerpts))))throw Error('Süreç hükmü bütün olay tarihlerini kapsamıyor.')
  }
  return v
}
export function latestProcessRag(bundle:ProcessRagBundle){const rows=new Map<string,ProcessRagAttempt>();for(const row of bundle.attempts){const old=rows.get(row.finding_id);if(!old||row.status==='llm_draft'||old.status!=='llm_draft')rows.set(row.finding_id,row)}return [...rows.values()]}
export function isProcessRagUpdate(next:ReviewResult,previous:ReviewResult,id:string){
  const value=getProcessRag(next);if(!value||!next.review_session_id||next.review_session_id===previous.review_session_id)return false
  const {process_rag_rationales:_old,review_session_id:_oldSession,...a}=previous,{process_rag_rationales:_new,review_session_id:_newSession,...b}=next
  const before=previous.process_rag_rationales?.attempts??[]
  return same(a,b)&&value.attempts.length===before.length+1&&same(value.attempts.slice(0,-1),before)&&value.attempts.at(-1)?.finding_id===id
}
