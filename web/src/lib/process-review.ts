import { canonicalDraftJSON } from '@/lib/model-rationales'
import type { CaseInput, Finding, ReviewResult, ReviewStatus } from '@/lib/procurement-legal'

export const PROCESS_VERSION = 'procurement_process_v1'
export const ACTIVITY_NAMES: Record<string,string> = { order:'Sipariş',approval:'Onay',research:'Fiyat araştırması',invoice:'Fatura',acceptance:'Kabul',receipt_rejected:'Olumsuz kabul',settlement:'Kesin ödeme',advance:'Avans',payment_unknown:'Türü bilinmeyen ödeme',payment_pending:'Bekleyen ödeme',payment_reversed:'Ters ödeme',cancelled_invoice:'İptal fatura',credit:'Alacak notu' }
export const PROCESS_ORIGINS = { workflow_rule:'Süreç kuralı',machine_learning:'ML modeli',process_mining:'Süreç madenciliği' } as const
export type ProcessEvent = { id:string;activity:string;date:string;table:string;record_id:string;date_field:string;record:Record<string,unknown> }
export type ProcessTrace = { id:string;order_id:string;buyer_id:string;method:string;currency:string;start:string;end:string;events:ProcessEvent[];
  daily_groups:{date:string;event_ids:string[];activities:Record<string,number>}[];activity_counts:Record<string,number>;features:Record<string,number>;
  model_eligible:boolean;rule_eligible:boolean;model_exclusions:string[];waits:{from_activity:string;to_activity:string;days:number;from_event_ids:string[];to_event_ids:string[]}[] }
export type ProcessFinding = { id:string;process_id:string;origin:keyof typeof PROCESS_ORIGINS;status:ReviewStatus;control:string;reason:string;title:string;event_ids:string[];calculation:Record<string,unknown>;basis:string;legal_verdict:'not_determined' }
export type ProcessOptions = { reference:CaseInput|null;calibration_start:string|null;order_before_invoice:boolean;acceptance_before_settlement:boolean;invoice_before_settlement:boolean }
export type ProcessReview = {version:typeof PROCESS_VERSION;analysis_sha256:string;policy_sha256:string;review_sha256:string;input:ProcessOptions;processes:ProcessTrace[];findings:ProcessFinding[];
  unlinked_record_ids:string[];feature_names:string[];learning:{status:string;reference_processes:number;models:{cohort:string[];state:string;train_process_ids:string[];calibration_process_ids:string[];threshold:number|null;tree_sha256:string|null}[];
  scores:{process_id:string;score:number;threshold:number;flag:boolean;model_tree_sha256:string;features:Record<string,number>}[];purged_processes:{id:string;reason:string}[];runtime_versions?:Record<string,string>};
  precision:'calendar_day_partial_order';retrospective:true;legal_validation:false;semantic_validation:false;real_precision:null;real_recall:null;statistical_threshold_is_legal_deadline:false }
const object=(v:unknown):v is Record<string,unknown>=>v!==null&&typeof v==='object'&&!Array.isArray(v)
const text=(v:unknown):v is string=>typeof v==='string'&&!!v.length
const strings=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(text)
const hash=(v:unknown):v is string=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v)
const finite=(v:unknown):v is number=>typeof v==='number'&&Number.isFinite(v)
const same=(a:unknown,b:unknown)=>canonicalDraftJSON(a)===canonicalDraftJSON(b)
const drafts=new Map<string,{sourceHash:string|undefined;options:ProcessOptions;fileName:string}>()
export function clearProcessDrafts(){drafts.clear()}
export function getProcessDraft(analysis:string,sourceHash?:string){const value=drafts.get(analysis);return value?.sourceHash===sourceHash?value:undefined}
export function keepProcessDraft(analysis:string,sourceHash:string|undefined,options:ProcessOptions,fileName:string){
  drafts.delete(analysis);drafts.set(analysis,{sourceHash,options,fileName})
  while(drafts.size>8)drafts.delete(drafts.keys().next().value!)
}

export function getProcessReview(result:ReviewResult):ProcessReview|undefined {
  const v=result.process_review
  if(!object(v)||v.version!==PROCESS_VERSION||v.analysis_sha256!==result.analysis_sha256||!hash(v.policy_sha256)||!hash(v.review_sha256)
    ||v.legal_validation!==false||v.semantic_validation!==false||v.real_precision!==null||v.real_recall!==null||v.retrospective!==true
    ||v.precision!=='calendar_day_partial_order'||v.statistical_threshold_is_legal_deadline!==false||!object(v.input)
    ||!Array.isArray(v.processes)||!Array.isArray(v.findings)||!object(v.learning)||!Array.isArray(v.learning.models)||!Array.isArray(v.learning.scores)
    ||!Array.isArray(v.learning.purged_processes)||!text(v.learning.status)||!strings(v.unlinked_record_ids)||!strings(v.feature_names))return
  const records=new Map(result.evidence.map(e=>[`${e.table}:${String(e.record.id)}`,e.record]))
  const orderIds=result.evidence.filter(e=>e.table==='orders').map(e=>String(e.record.id))
  if(v.processes.length!==orderIds.length)return
  const processIds=new Set<string>(),events=new Map<string,ProcessEvent>()
  for(const row of v.processes){
    if(!object(row)||!text(row.id)||processIds.has(row.id)||!text(row.order_id)||!orderIds.includes(row.order_id)||row.id!==`process:${row.order_id}`
      ||!Array.isArray(row.events)||!row.events.length||!Array.isArray(row.daily_groups)||!strings(row.model_exclusions)||typeof row.model_eligible!=='boolean'||typeof row.rule_eligible!=='boolean'
      ||!object(row.features)||!Object.values(row.features).every(finite)||!object(row.activity_counts)||!Array.isArray(row.waits))return
    processIds.add(row.id)
    const order=records.get(`orders:${row.order_id}`)
    if(!order||row.buyer_id!==order.buyer_id||row.method!==order.method||row.currency!==order.currency)return
    const rowEvents=new Set<string>()
    for(const e of row.events){
      if(!object(e)||!text(e.id)||events.has(e.id)||!text(e.table)||!text(e.record_id)||!text(e.activity)||!(e.activity in ACTIVITY_NAMES)
        ||!text(e.date)||!text(e.date_field)||!['date','approval_date','market_research_date'].includes(e.date_field)
        ||!object(e.record)||!same(e.record,records.get(`${e.table}:${e.record_id}`))||e.record[e.date_field]!==e.date
        ||e.id!==`current:${e.table}:${e.record_id}:${e.date_field}`)return
      rowEvents.add(e.id);events.set(e.id,e as unknown as ProcessEvent)
    }
    const grouped=new Set<string>()
    for(const group of row.daily_groups){
      if(!object(group)||!text(group.date)||!strings(group.event_ids)||!object(group.activities))return
      for(const id of group.event_ids){if(!rowEvents.has(id)||grouped.has(id)||events.get(id)?.date!==group.date)return;grouped.add(id)}
    }
    if(grouped.size!==rowEvents.size)return
  }
  const ids=new Set<string>()
  for(const f of v.findings){
    if(!object(f)||!text(f.id)||ids.has(f.id)||!text(f.process_id)||!processIds.has(f.process_id)||!text(f.origin)||!(f.origin in PROCESS_ORIGINS)
      ||!['review_candidate','insufficient_evidence'].includes(String(f.status))||!text(f.title)||!text(f.reason)||!strings(f.event_ids)
      ||!object(f.calculation)||f.legal_verdict!=='not_determined')return
    ids.add(f.id)
    const process=v.processes.find(p=>p.id===f.process_id)!
    if(!f.event_ids.every(id=>process.events.some((e:ProcessEvent)=>e.id===id)))return
  }
  for(const score of v.learning.scores){
    if(!object(score)||!text(score.process_id)||!processIds.has(score.process_id)||!finite(score.score)||!finite(score.threshold)
      ||typeof score.flag!=='boolean'||score.flag!==(score.score>score.threshold)||!hash(score.model_tree_sha256))return
  }
  for(const model of v.learning.models){
    if(!object(model)||!strings(model.cohort)||!text(model.state)||!strings(model.train_process_ids)||!strings(model.calibration_process_ids)
      ||(model.state==='fitted'?(!finite(model.threshold)||!hash(model.tree_sha256)):(model.threshold!==null||model.tree_sha256!==null)))return
  }
  return v as unknown as ProcessReview
}

export async function verifyProcessDigest(result:ReviewResult){
  const value=getProcessReview(result);if(!value)throw Error('Süreç incelemesinin kayıt bağlantıları doğrulanamadı.')
  const {review_sha256,...body}=value
  const raw=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonicalDraftJSON(body)))
  const actual=Array.from(new Uint8Array(raw),n=>n.toString(16).padStart(2,'0')).join('')
  if(actual!==review_sha256)throw Error('Süreç ve model kaydı eksik veya değişmiş.')
  return value
}
export function isProcessUpdate(next:ReviewResult,previous:ReviewResult){
  const {process_review:old,process_rag_rationales:oldRag,review_session_id:_oldToken,...oldBase}=previous
  const {process_review:updated,process_rag_rationales:newRag,review_session_id:_nextToken,...newBase}=next
  return !!getProcessReview(next)&&!!next.review_session_id&&next.review_session_id!==previous.review_session_id&&same(oldBase,newBase)
    &&(old?.review_sha256===updated?.review_sha256?same(oldRag,newRag):newRag===undefined)
}

export type QueueFinding = {id:string;title:string;status:ReviewStatus;observation:string;method:string;recordFinding?:Finding;processFinding?:ProcessFinding}
export function processObservation(f:ProcessFinding){
  if(f.control==='isolation_forest')return `Geçmiş kayıtlarda kalibre edilen inceleme eşiği aşıldı: skor ${Number(f.calculation.score).toFixed(4)}, eşik ${Number(f.calculation.threshold).toFixed(4)}.`
  if(f.control==='reference_wait')return `${String(f.calculation.days)} gün gözlendi; geçmiş örneklerdeki inceleme eşiği ${String(f.calculation.reference_quantile_days)} gün. Bu eşik hukuki süre değildir.`
  const names:Record<string,string>={reversed_first_stage_order:'Bildirilen iş akışındaki ilk aşama sırası ters görünüyor.',same_day_order_unknown:'Olaylar aynı gün; gün içi sıra belirlenemiyor.',missing_stage:'Sıra kıyası için aşama kaydı eksik.',complex_trace:'Avans, iptal, ters kayıt veya karmaşık iz nedeniyle kesin sıra değerlendirilmedi.',multiple_events_need_document_matching:'Birden fazla kabul veya ödeme var; yalnız ilk olay sırası, bütün belge bağlantılarını doğrulamaz.',missing_stage_in_declared_complete_history:'Tam olduğu bildirilen geçmişte gerekli önceki aşamanın kaydı görülmüyor.'}
  return names[f.reason]??'Kaynak kayıtlar ve hesaplama birlikte incelenmeli.'
}
export function commonFindings(result:ReviewResult):QueueFinding[]{
  return [...result.findings.map(f=>({id:f.id,title:f.title,status:f.status,observation:f.observation,method:'Kayıt kuralı',recordFinding:f})),
    ...(getProcessReview(result)?.findings??[]).map(f=>({id:f.id,title:f.title,status:f.status,observation:processObservation(f),method:PROCESS_ORIGINS[f.origin],processFinding:f}))]
}
