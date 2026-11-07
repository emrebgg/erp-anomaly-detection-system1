import {useEffect,useId,useRef,useState,type ChangeEvent} from 'react'
import {Download,Upload,Workflow} from 'lucide-react'
import {Button} from '@/components/ui/button'
import {Input} from '@/components/ui/input'
import {previewProcurementFile} from '@/lib/procurement-import'
import {jsonRequest,localRequest} from '@/lib/local-workspace'
import {isReviewResult,type ReviewResult} from '@/lib/procurement-legal'
import {ACTIVITY_NAMES,PROCESS_ORIGINS,getProcessReview,getProcessDraft,keepProcessDraft,isProcessUpdate,processObservation,verifyProcessDigest,type ProcessFinding,type ProcessOptions,type ProcessReview} from '@/lib/process-review'

const defaults:ProcessOptions={reference:null,calibration_start:null,order_before_invoice:false,acceptance_before_settlement:false,invoice_before_settlement:false}
const exclusionNames:Record<string,string>={incomplete_history:'Geçmişin tamlığı bildirilmedi',complex_or_reversed_trace:'Avans, ters kayıt veya karmaşık iz',not_fully_settled:'Tam kapanmış ödeme izi yok',missing_invoice_identity:'Fatura kimliği eksik',mixed_currency:'Para birimleri farklı',invoice_identity_crosses_partitions:'Aynı belge kimliği farklı dönemlerde birlikte görünüyor',invoice_identity_shared_by_processes:'Bir belge kimliği farklı süreçlere dağılıyor; bağımsız süreç sayılmadı'}
const stateNames:Record<string,string>={not_requested:'Geçmiş veri eklenmedi; ML çalıştırılmadı.',evaluated:'Geçmiş ve inceleme dönemleri ayrıldı.',insufficient_reference:'Yeterli bağlı geçmiş süreç bulunamadı.',model_library_unavailable:'Süreç modeli için gerekli yerel bileşen kurulu değil.'}

export function ProcessFindingDetail({finding,review}:{finding:ProcessFinding;review:ProcessReview}){
  const process=review.processes.find(p=>p.id===finding.process_id)!
  const events=process.events.filter(e=>finding.event_ids.includes(e.id))
  return <section className="space-y-4 rounded-xl border bg-card p-5" data-testid="process-finding-detail"><h3 className="font-semibold">{finding.title}</h3><p className="text-xs text-muted-foreground">{PROCESS_ORIGINS[finding.origin]} · Sipariş {process.order_id}</p><p className="text-sm leading-7">{processObservation(finding)}</p><p className="rounded-lg bg-muted/40 p-3 text-xs leading-6">Süreç veya ML işareti, tek başına mevzuat ihlali veya nedenin kanıtı değildir. Bekleme eşiği geçmiş kayıtlardan gelir; hukuki süre sayılmaz.</p><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th className="p-2">Tarih</th><th className="p-2">Olay</th><th className="p-2">Kaynak</th></tr></thead><tbody>{events.map(e=><tr key={e.id} className="border-t"><td className="p-2 whitespace-nowrap">{e.date}</td><td className="p-2">{ACTIVITY_NAMES[e.activity]}</td><td className="break-words p-2">{e.table} / {e.record_id}</td></tr>)}</tbody></table></div></section>
}

export function ProcessReviewPanel({result,onUpdated,initialOptions}:{result:ReviewResult;onUpdated?:(next:ReviewResult)=>void;initialOptions?:ProcessOptions}){
  const review=getProcessReview(result)
  const draft=onUpdated?getProcessDraft(result.analysis_sha256,review?.review_sha256):undefined
  const [options,setOptions]=useState<ProcessOptions>(draft?.options??review?.input??initialOptions??defaults)
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[fileName,setFileName]=useState(draft?.fileName??'')
  const [verifiedReview,setVerifiedReview]=useState<ProcessReview>()
  const [selected,setSelected]=useState(review?.findings.find(f=>f.status==='review_candidate')?.process_id??review?.processes[0]?.id??'')
  const pending=useRef<AbortController|null>(null),file=useRef<HTMLInputElement|null>(null),id=useId()
  const verified=!!review&&verifiedReview===review
  useEffect(()=>()=>pending.current?.abort(),[])
  useEffect(()=>{if(onUpdated)keepProcessDraft(result.analysis_sha256,review?.review_sha256,options,fileName)},[onUpdated,result.analysis_sha256,review?.review_sha256,options,fileName])
  useEffect(()=>{let alive=true;if(review)void verifyProcessDigest(result).then(v=>{if(alive)setVerifiedReview(v)}).catch(e=>{if(alive)setError(e instanceof Error?e.message:'Süreç kaydı doğrulanamadı.')});return()=>{alive=false}},[review,result])
  async function upload(event:ChangeEvent<HTMLInputElement>){
    const item=event.target.files?.[0];event.target.value='';if(!item)return
    const controller=new AbortController();pending.current=controller;setBusy(true);setError('')
    try{const value=await previewProcurementFile(item,controller.signal);if(!controller.signal.aborted){setOptions({...options,reference:{...value.input,provider:'template'}});setFileName(item.name)}}catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:'Geçmiş dosyası okunamadı.')}finally{if(!controller.signal.aborted)setBusy(false)}
  }
  async function example(){
    setBusy(true);setError('');const controller=new AbortController();pending.current=controller
    try{const data=await localRequest<{options:ProcessOptions;synthetic:true}>('/api/operator/process-example',{signal:controller.signal});if(!controller.signal.aborted&&data.synthetic===true){setOptions(data.options);setFileName('Sentetik geçmiş örneği')}}catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:'Örnek yüklenemedi.')}finally{if(!controller.signal.aborted)setBusy(false)}
  }
  async function run(){
    if(!onUpdated||!result.review_session_id||busy)return
    const controller=new AbortController();pending.current=controller;setBusy(true);setError('')
    try{
      const next=await localRequest<unknown>('/api/operator/process-review',{...jsonRequest('POST',{...options,session_id:result.review_session_id,expected_analysis_sha256:result.analysis_sha256,expected_process_sha256:review?.review_sha256}),signal:controller.signal})
      if(controller.signal.aborted)return
      if(!isReviewResult(next)||!isProcessUpdate(next,result))throw Error('Süreç sonucu görüntülenen incelemeyle eşleşmedi.')
      await verifyProcessDigest(next);if(!controller.signal.aborted)onUpdated(next)
    }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:'Süreç incelemesi tamamlanamadı.')}finally{if(!controller.signal.aborted)setBusy(false)}
  }
  function download(){
    if(!review||!verified)return
    const url=URL.createObjectURL(new Blob([JSON.stringify(review,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='surec-model-kayitlari.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
  const active=review?.processes.find(p=>p.id===selected)??review?.processes[0]
  const scores=review?.learning.scores.filter(s=>s.process_id===active?.id)??[]
  if(!onUpdated&&!review)return null
  return <section className="space-y-4 rounded-xl border bg-card p-5 sm:p-6" data-testid="process-review-panel"><h2 className="flex items-center gap-2 font-semibold"><Workflow className="size-4" aria-hidden/>Süreç ve ML incelemesi</h2><p className="text-sm leading-7 text-muted-foreground">Siparişe açıkça bağlı onay, fatura, kabul ve ödeme kayıtları gün bazında izlenir. Tekrarlar ve beklemeler görünür; aynı gün içindeki sıra varsayılmaz. İstatistiksel inceleme için daha önce tamamlanmış geçmiş kayıtlar gerekir.</p>
    {onUpdated&&result.review_session_id&&<div className="space-y-4"><fieldset disabled={busy} className="space-y-2"><legend className="mb-2 text-sm font-medium">Bildirilen iş akışı · mevzuat hükmü değildir</legend>{([['order_before_invoice','Sipariş, fatura girişinden önce bekleniyor'],['acceptance_before_settlement','Kesin ödemeden önce kabul bekleniyor'],['invoice_before_settlement','Kesin ödemeden önce fatura bekleniyor']] as const).map(([key,label])=><label key={key} className="flex gap-2 text-sm"><input type="checkbox" checked={options[key]} onChange={e=>setOptions({...options,[key]:e.target.checked})}/>{label}</label>)}</fieldset><div className="space-y-3 rounded-lg border p-4"><p className="text-sm font-medium">Geçmiş kayıtlar · isteğe bağlı</p><p className="text-xs leading-6 text-muted-foreground">Öğrenme ve kalibrasyon ayrı dönemlerdir. İncelenen kayıtlar model eğitimine girmez. Aynı alıcı, alım yöntemi ve para biriminde en az yirmi öğrenme, on kalibrasyon süreci gerekir; bu sayı doğruluk garantisi değildir.</p><input ref={file} type="file" accept=".json,.xlsx" className="sr-only" aria-label="Geçmiş satın alma dosyası" disabled={busy} onChange={upload}/><div className="flex flex-wrap gap-2"><Button variant="outline" size="sm" disabled={busy} onClick={()=>file.current?.click()}><Upload aria-hidden/>Geçmiş dosyası yükle</Button>{result.context.data_origin==='synthetic_demo'&&result.evidence.some(e=>e.table==='orders'&&e.record.id==='CURRENT-SLOW-REPEAT')&&<Button variant="outline" size="sm" disabled={busy} onClick={example}>Bu örneğin geçmişini kullan</Button>}{options.reference&&<Button variant="ghost" size="sm" disabled={busy} onClick={()=>{setOptions({...options,reference:null,calibration_start:null});setFileName('')}}>Geçmişi kaldır</Button>}</div>{options.reference&&<><p className="text-xs text-muted-foreground">{fileName||'Kayıtlı referans'} · {options.reference.orders.length} sipariş</p><label htmlFor={id} className="block text-sm">Kalibrasyon başlangıcı</label><Input id={id} type="date" value={options.calibration_start??''} disabled={busy} onChange={e=>setOptions({...options,calibration_start:e.target.value||null})}/></>}</div><Button variant="outline" disabled={busy||!!options.reference&&!options.calibration_start} onClick={run}><Workflow aria-hidden/>{busy?'Süreç ve model hesaplanıyor…':'Süreç ve modeli incele'}</Button></div>}
    {error&&<p role="alert" className="text-sm text-destructive">{error}</p>}
    {review&&verified&&<div className="space-y-4" data-testid="process-review-output"><p className="text-sm">{review.processes.length} bağlı süreç · {review.findings.filter(f=>f.status==='review_candidate').length} inceleme işareti · {new Set(review.findings.filter(f=>f.status==='review_candidate').map(f=>f.process_id)).size} ayrı işaretli süreç</p><p className="text-xs leading-6 text-muted-foreground">{stateNames[review.learning.status]??review.learning.status} Aynı süreçteki model ve bekleme işaretleri bağımsız doğrulama sayılmaz.</p><div className="grid gap-2 sm:grid-cols-3">{review.learning.models.map(m=><p key={m.cohort.join(':')} className="rounded-lg bg-muted/40 p-3 text-xs leading-6">{m.cohort.join(' · ')}<br/>{m.train_process_ids.length} öğrenme / {m.calibration_process_ids.length} kalibrasyon<br/>{m.state==='fitted'?'Model hesaplandı':m.state==='constant_reference'?'Geçmiş özellikleri sabit; ML puanı üretilmedi':'Referans sayısı yetersiz; ML puanı üretilmedi'}</p>)}</div>{active&&<><label htmlFor={id+'-process'} className="block text-sm">Gösterilecek süreç</label><select id={id+'-process'} className="w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm" value={active.id} onChange={e=>setSelected(e.target.value)}>{review.processes.map(p=><option key={p.id} value={p.id}>{p.order_id}</option>)}</select><p className="text-xs leading-6 text-muted-foreground">{active.model_eligible?'Bağlı ve kapanmış iz; hesaplanmış ML skoru varsa aşağıda gösterilir.':`ML kıyası yapılmadı: ${active.model_exclusions.map(code=>exclusionNames[code]??code).join(' · ')}`}</p>{scores.map(s=><p key={s.process_id} className="text-sm">ML skoru {s.score.toFixed(4)} · İnceleme eşiği {s.threshold.toFixed(4)} · {s.flag?'İstatistiksel aday':'Bu eşik altında; bütün kontrollerin uygunluğu anlamına gelmez'}</p>)}<div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th className="p-2">Gün</th><th className="p-2">Aynı gün olayları</th></tr></thead><tbody>{active.daily_groups.map(g=><tr key={g.date} className="border-t"><td className="p-2 whitespace-nowrap">{g.date}</td><td className="p-2">{Object.entries(g.activities).map(([a,n])=>`${ACTIVITY_NAMES[a]} × ${n}`).join(' · ')}</td></tr>)}</tbody></table></div></>}<Button variant="outline" size="sm" onClick={download}><Download aria-hidden/>Süreç ve model kaydını indir</Button><p className="text-xs leading-6 text-muted-foreground">Kaynak kayıtlar, eğitim/kalibrasyon kimlikleri ve hesaplamalar indirmede yer alır. Bulgular ortak inceleme listesine eklenir. Dosyanızda tutmak için incelemeyi kaydedin.</p></div>}
  </section>
}
