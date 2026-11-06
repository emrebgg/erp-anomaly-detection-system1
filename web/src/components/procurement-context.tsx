import { ChevronDown } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import type { CaseInput, Context } from '@/lib/procurement-legal'
import { ProcurementOrderInputs } from '@/components/procurement-order-inputs'
import { ProcurementLineInputs } from '@/components/procurement-line-inputs'
import { ProcurementCommitteeInput } from '@/components/procurement-committee-input'
import { INSTITUTIONS } from '@/lib/procurement-display'

const selectClass = 'w-full rounded-md border bg-background px-3 py-2 text-sm'
const SCOPE_LABELS = { procurement_scope: 'Kamu ihale mevzuatı', budget_scope: 'Kamu bütçe mevzuatı', acceptance_scope: 'Mal kabul yönetmeliği' }

export function ProcurementContext({ input, onChange }: { input: CaseInput; onChange: (v: CaseInput) => void }) {
  function update(patch: Partial<Context>) {
    let context = { ...input.context, ...patch }
    if (patch.institution_type && patch.institution_type !== input.context.institution_type) {
      context = { ...context, procurement_scope: 'unknown', budget_scope: 'unknown', scope_reference: '', acceptance_scope: 'unknown', acceptance_scope_reference: '' }
    }
    onChange({ ...input, context })
  }
  return <div className="divide-y rounded-lg border">
    <details className="group p-4"><summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-sm"><span><span className="block font-medium">Kurum ve mevzuat kapsamı</span><span className="mt-1 block text-xs text-muted-foreground">{INSTITUTIONS[input.context.institution_type]} · {input.context.country === 'TR' ? 'Türkiye' : input.context.country === 'foreign' ? 'Türkiye dışında' : 'Ülke bilinmiyor'} · {input.context.audit_date}</span></span><ChevronDown className="size-4 shrink-0 text-muted-foreground group-open:rotate-180" aria-hidden /></summary>
      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3"><div className="space-y-2"><Label htmlFor="institution">Kurum türü</Label><select id="institution" className={selectClass} value={input.context.institution_type} onChange={e => update({ institution_type: e.target.value as Context['institution_type'] })}>{Object.entries(INSTITUTIONS).map(([id, title]) => <option key={id} value={id}>{title}</option>)}</select></div><div className="space-y-2"><Label htmlFor="country">İşlemin ülke kapsamı</Label><select id="country" className={selectClass} value={input.context.country} onChange={e => update({ country: e.target.value as Context['country'] })}><option value="unknown">Bilinmiyor</option><option value="TR">Türkiye</option><option value="foreign">Türkiye dışında</option></select></div><div className="space-y-2"><Label htmlFor="audit-date">Denetim tarihi</Label><Input id="audit-date" type="date" value={input.context.audit_date} onChange={e => update({ audit_date: e.target.value })} /></div>
        {Object.entries(SCOPE_LABELS).map(([name, label]) => { const key = name as keyof typeof SCOPE_LABELS; return <div key={key} className="space-y-2"><Label htmlFor={key}>{label}</Label><select id={key} className={selectClass} value={input.context[key] ?? 'unknown'} onChange={e => update({ [key]: e.target.value })}><option value="unknown">Henüz doğrulanmadı</option><option value="included">Kapsamda · belge referansı gerekir</option><option value="exempt">Kapsam dışında / istisna</option></select></div> })}
        <div className="space-y-2 sm:col-span-2"><Label htmlFor="scope-ref">Kurum statüsü ve kapsam belgesi</Label><Input id="scope-ref" maxLength={500} value={input.context.scope_reference} placeholder="Belge veya değerlendirme referansı" onChange={e => update({ scope_reference: e.target.value })} /></div><div className="space-y-2"><Label htmlFor="acceptance-scope-ref">Mal kabul sözleşme dayanağı</Label><Input id="acceptance-scope-ref" maxLength={500} value={input.context.acceptance_scope_reference ?? ''} onChange={e => update({ acceptance_scope_reference: e.target.value })} /></div></div>
      <p className="mt-4 text-xs leading-relaxed text-muted-foreground">Bilinmeyen kapsamlar tahmin edilmez. Belge referansı, belgenin içeriğinin veya hukuki geçerliliğinin doğrulandığı anlamına gelmez.</p>
    </details>
    <details className="group p-4"><summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-sm font-medium">Kayıt ayrıntıları<ChevronDown className="size-4 text-muted-foreground group-open:rotate-180" aria-hidden /></summary><ProcurementOrderInputs orders={input.orders} onChange={orders => onChange({ ...input, orders })} /><ProcurementLineInputs input={input} onChange={onChange} /><div className="mt-4 space-y-3">{input.receipts.map((row, index) => <ProcurementCommitteeInput key={`${index}:${String(row.id)}`} id={`receipt-${index}`} row={row} onChange={patch => onChange({ ...input, receipts: input.receipts.map((item, i) => i === index ? { ...item, ...patch } : item) })} />)}</div></details>
    <details className="group p-4"><summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-sm font-medium">Belge tamlığı ve ek açıklama<ChevronDown className="size-4 text-muted-foreground group-open:rotate-180" aria-hidden /></summary><div className="mt-4 space-y-3 text-sm"><label className="flex items-start gap-2"><input className="mt-1" type="checkbox" checked={input.receipts_complete} onChange={e => onChange({ ...input, receipts_complete: e.target.checked })} />Kabul belgeleri denetim tarihine kadar tam</label><label className="flex items-start gap-2"><input className="mt-1" type="checkbox" checked={input.payments_complete} onChange={e => onChange({ ...input, payments_complete: e.target.checked })} />Ödeme ve ters kayıt geçmişi tam</label><p className="text-xs leading-relaxed text-muted-foreground">Yalnız doğruladığınız tamlık beyanlarını işaretleyin. Eksik aktarım, belge yokluğu sayılmaz.</p><div className="space-y-2 pt-2"><Label htmlFor="exception-note">Bilinen istisna veya açıklama</Label><Textarea id="exception-note" maxLength={1000} value={input.exception_note ?? ''} onChange={e => onChange({ ...input, exception_note: e.target.value })} placeholder="Örn. belgeli avans veya kısmi kabul." /></div></div></details>
  </div>
}
