import { ModelRationalePanel } from '@/components/model-rationale-panel'
import { useState } from 'react'
import { ProcurementFinding } from '@/components/procurement-finding'
import { TenderResults } from '@/components/tender-results'
import { ContractResults } from '@/components/contract-results'
import { PaymentResults } from '@/components/payment-results'
import { BudgetResults } from '@/components/budget-results'
import { EvidenceRecords } from '@/components/procurement-records'
import { getTenderReview } from '@/lib/tender-review'
import { getContractReview } from '@/lib/contract-review'
import { getPaymentReview } from '@/lib/payment-review'
import { getBudgetReview } from '@/lib/budget-review'
import { INSTITUTIONS } from '@/lib/procurement-display'
import type { LocalReviewPacket } from '@/lib/local-review-packet'
import { LEGACY_STATE_NOTICE, mayHaveDefaultedStates } from '@/lib/local-state-origin'

const field = 'w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
export function LocalReviewRecords({ packet }: { packet: LocalReviewPacket }) {
  const context = packet.evidence.context
  const labels: Record<string,string> = { TR: 'Türkiye', foreign: 'Yabancı ülke', unknown: 'Bilinmiyor', included: 'Dahil olduğu beyan edildi', exempt: 'Kapsam dışında' }
  return <div className="mt-4 space-y-5"><dl className="grid gap-3 rounded-lg bg-muted/30 p-4 text-sm sm:grid-cols-2">{[['Ülke',labels[String(context.country)] ?? context.country],['Kurum türü',INSTITUTIONS[context.institution_type as keyof typeof INSTITUTIONS] ?? context.institution_type],['Kamu ihale kapsamı',labels[String(context.procurement_scope)] ?? context.procurement_scope],['Denetim tarihi',context.audit_date],['Kapsam dayanağı',context.scope_reference || 'Bildirilmedi']].map(([label,value]) => <div key={String(label)}><dt className="text-xs text-muted-foreground">{String(label)}</dt><dd className="mt-1 break-words">{String(value)}</dd></div>)}</dl>
    <p className="text-xs leading-6 text-muted-foreground">Kayıtların ve bütün yıllık geçmişin tamlığı kurum beyanıdır; bağımsız doğrulanmış sayılmaz. Kayıt kimlikleri bu pakette alan ve tablo sırasına göre ayrıdır.</p>
    {mayHaveDefaultedStates(packet.evidence.case_reference.source_app_version) && packet.evidence.records.some(r => ['invoices','payments','orders','invoice_lines','receipt_lines','bank_transactions','increases'].includes(r.table)) && <p className="rounded-lg border p-4 text-sm leading-relaxed" data-testid="legacy-state-origin">{LEGACY_STATE_NOTICE}</p>}
    <EvidenceRecords records={packet.evidence.records.map(r => ({ id: r.id, table: r.table, record: { ...r.fields, id: r.original_id } }))} />
  </div>
}
export function LocalReviewSources({ packet }: { packet: LocalReviewPacket }) {
  return <div className="mt-4 space-y-3"><p className="text-xs leading-6 text-muted-foreground">Kaynak havuzu uygulamanın seçili hükümlerini içerir; bütün mevzuat değildir. Gerekli başka belge veya düzenlemeleri görüşünüze ekleyin. Dosya bütünlüğü somut olayın hukuken doğrulandığını göstermez.</p>{packet.evidence.reference_materials.map(source => {
    const material = source.material
    const excerpts = Array.isArray(material.excerpts) ? material.excerpts : Array.isArray(material.source_excerpts) ? material.source_excerpts : []
    const docs = material.documents && typeof material.documents === 'object' && !Array.isArray(material.documents) ? Object.values(material.documents) : [{ url: material.url }]
    return <details key={source.id} className="rounded-lg border p-4"><summary className="cursor-pointer text-sm font-medium">{source.title}</summary><div className="mt-3 space-y-3 text-sm leading-7">{typeof material.summary === 'string' && <p>{material.summary}</p>}{typeof material.verification_limit === 'string' && <p>{material.verification_limit}</p>}{typeof material.verification_scope === 'string' && <p>{material.verification_scope}</p>}{typeof material.mapping_limit === 'string' && <p className="text-xs text-muted-foreground">{material.mapping_limit}</p>}{typeof material.edition === 'string' && <p className="text-xs text-muted-foreground">{material.edition}</p>}{excerpts.map((e,i) => e && typeof e === 'object' && typeof e.text === 'string' ? <blockquote key={i} className="whitespace-pre-line border-l-2 pl-3 text-xs leading-6 text-muted-foreground">{e.text}</blockquote> : null)}{docs.map((d,i) => d && typeof d === 'object' && 'url' in d && typeof d.url === 'string' && /^https:\/\/(?:[a-z0-9-]+\.)+gov\.tr\//i.test(d.url) ? <a key={i} href={d.url} target="_blank" rel="noreferrer" className="block break-all text-xs underline">Resmî belgeyi aç · {i+1}</a> : null)}</div></details>
  })}</div>
}
export default function LocalReviewAutomatic({ packet }: { packet: LocalReviewPacket }) {
  const result = packet.analysis?.result
  const [selected, setSelected] = useState(result?.findings[0]?.id ?? '')
  if (!result) return null
  const finding = result.findings.find(f => f.id === selected) ?? result.findings[0]
  const tender = getTenderReview(result), contract = getContractReview(result), payment = getPaymentReview(result), budget = getBudgetReview(result)
  return <div className="mt-5 space-y-5">{finding && <><label className="block space-y-2 text-sm"><span>Otomatik bulgu</span><select className={field} value={finding.id} onChange={e => setSelected(e.target.value)}>{result.findings.map(f => <option key={f.id} value={f.id}>{f.title}</option>)}</select></label><ProcurementFinding key={finding.id} finding={finding} result={result} /></>}{tender && <TenderResults value={tender} />}{contract && <ContractResults value={contract} />}{payment && <PaymentResults value={payment} />}{budget && <BudgetResults value={budget} />}{result.model_rationales && <><p className="text-xs leading-6 text-muted-foreground">Yazılı model metnini “Modelin yazdığı gerekçe taslağının değerlendirmesi” alanında puanlayın. Hesaplanan gerekçe ile dayanak ve belge önceliği seçimi ayrı değerlendirilir.</p><ModelRationalePanel result={result} /></>}{!finding && !tender && !contract && !payment && !budget && <p className="text-sm">Otomatik bulgu üretilmedi. Dosyanın genelinde kaçırılmış işaret veya eksik belge görüşü yazabilirsiniz.</p>}</div>
}
