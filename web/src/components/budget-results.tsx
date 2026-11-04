import { useMemo, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { GenerationOrigin, GenerationSummary } from '@/components/generation-summary'
import { modelSelected } from '@/lib/generation'
import type { BudgetCheck, BudgetReview } from '@/lib/budget-review'

const labels: Record<string, string> = { review_candidate: 'İnceleme adayı', insufficient_evidence: 'Kanıt eksik', no_signal: 'Bu kontrolde işaret yok', excluded: 'Kapsam dışında' }
const categories = { goods: 'Mal', services: 'Hizmet', works: 'Yapım' }

function CheckDetails({ value, checks }: { value: BudgetReview; checks: BudgetCheck[] }) {
  const initial = checks.find(c => c.status === 'review_candidate') || checks.find(c => c.status === 'insufficient_evidence') || checks.at(-1)
  const [active, setActive] = useState(initial?.id || '')
  const check = checks.find(c => c.id === active) || initial
  const entry = value.entries.find(e => e.finding_id === check?.id)
  if (!check) return <p>Bu bütçe grubu için tarih kesiti bulunamadı.</p>
  return <div className="space-y-5">
    <label className="block space-y-2 text-sm font-medium"><span>Gösterilecek tarih kesiti</span><select className="w-full rounded-md border bg-background px-3 py-2" value={check.id} onChange={e => setActive(e.target.value)}>
      {checks.map(c => <option key={c.id} value={c.id}>{c.date} · {labels[c.status]}</option>)}
    </select></label>
    <article className="space-y-5 rounded-xl border bg-card p-5" data-testid="budget-check-detail">
      <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">{check.date} · Yıllık harcama karşılaştırması</h3><Badge variant="outline">{labels[check.status]}</Badge></div>
      <p className="text-sm leading-7">{check.observation}</p>
      {check.threshold_bases.includes('62i-4-5') && <p className="rounded-lg bg-muted/40 p-3 text-sm leading-7">Düşük ödenek için Tebliğ 4/5 koşulu hesapta dikkate alındı.</p>}
      {check.threshold_bases.includes('62i-4-6') && <p className="rounded-lg bg-muted/40 p-3 text-sm leading-7">Tebliğ 4/6 uyarınca standart limit karşılığı da dikkate alındı.</p>}
      {entry && <GenerationOrigin value={value} entry={entry} />}
      <dl className="divide-y rounded-lg border">{check.facts.map(f => <div key={f.id} className="space-y-1 p-3 text-sm"><dt className="text-muted-foreground">{f.label}</dt><dd className="break-words font-semibold tabular-nums">{f.value}</dd><dd className="break-all text-xs text-muted-foreground">Kaynak kayıtlar: {f.evidence_ids.join(', ')}</dd></div>)}</dl>
      {entry ? <>
        <div><h4 className="text-sm font-semibold">Mevzuata dayalı gerekçe</h4><p className="mt-2 text-xs leading-6 text-muted-foreground">{entry.state === 'conditional_concern' ? 'Koşullu aykırılık şüphesi; kesin hukuki sonuç belirlenmedi.' : 'Hukuki dayanak veya işlem kanıtı tamamlanmadı.'}</p></div>
        {entry.arguments.map(a => <section key={a.id} className="space-y-3 rounded-lg bg-muted/30 p-4 text-sm leading-7"><h4 className="font-semibold">{a.law} · m. {a.article}</h4>
          {modelSelected(value, entry) && entry.selection?.argument_ids.includes(a.id) && <Badge variant="outline">Modelin seçtiği dayanak</Badge>}
          <p>{a.norm_paraphrase}</p><p><strong>Bulgu ile ilişkisi:</strong> {a.rule_connection}</p><p>{a.conditional_application}</p>
          <details><summary className="cursor-pointer font-medium">Seçili resmî hüküm metni</summary>{a.source_excerpts.map(x => <blockquote key={x.id} className="mt-3 whitespace-pre-line border-l-2 pl-3 text-xs leading-6 text-muted-foreground">{x.text}</blockquote>)}</details>
        </section>)}
        <div><h4 className="text-sm font-semibold">Doğrulanması gerekenler</h4><ul className="mt-2 list-disc space-y-2 pl-5 text-sm leading-7">{[...entry.questions].sort((a,b) => Number(entry.selection?.question_ids.includes(b.id)) - Number(entry.selection?.question_ids.includes(a.id))).map(q => <li key={q.id}>{q.text}{modelSelected(value, entry) && entry.selection?.question_ids.includes(q.id) && <span className="ml-2 text-xs font-medium text-teal-800 dark:text-teal-300">Modelin önceliği</span>}</li>)}</ul></div>
        <details><summary className="cursor-pointer text-sm font-medium">Sonucu değiştirebilecek açıklamalar</summary><ul className="mt-3 list-disc pl-5 text-sm leading-7">{entry.counterpoints.map(c => <li key={c.id}>{c.text}</li>)}</ul></details>
      </> : <p className="text-xs leading-6 text-muted-foreground">Bu tarih kesitinde görüşsüz aşım adayı oluşmadı. Bu sonuç diğer satın alma koşullarının veya belgelerin hukuken doğrulandığı anlamına gelmez.</p>}
    </article>
  </div>
}

export function BudgetResults({ value }: { value: BudgetReview }) {
  const [selected, setSelected] = useState(value.input.scopes[0].id)
  const checks = useMemo(() => value.checks.filter(c => c.budget_id === selected), [value.checks, selected])
  return <section className="space-y-5" aria-label="Yıllık alım incelemesi sonucu">
    <div><h2 className="text-xl font-semibold">Yıllık alım sınırı sonuçları</h2><Badge variant="outline" className="mt-2">{value.input.context.data_origin === 'user_supplied' ? 'Kullanıcının kayıtları' : 'Örnek / sentetik veri'}</Badge><p className="mt-3 text-sm leading-7 text-muted-foreground">Yüzde 10, düşük ödenek istisnaları ve Kurul görüşü birlikte değerlendirildi. Her tarih kesiti kendi ödenek ve belge durumuyla gösterilir.</p></div>
    <GenerationSummary value={value} />
    <div className="grid gap-3 rounded-xl border p-4 sm:grid-cols-3">{[['İncelenen tarih kesiti', value.checks.length], ['Aday tarih kesiti', value.checks.filter(c => c.status === 'review_candidate').length], ['Kanıt eksik tarih kesiti', value.checks.filter(c => c.status === 'insufficient_evidence').length]].map(([label,count]) => <div key={label}><p className="text-2xl font-semibold tabular-nums">{count}</p><p className="mt-1 text-xs text-muted-foreground">{label}</p></div>)}</div>
    <label className="block space-y-2 text-sm font-medium"><span>İncelenecek bütçe grubu</span><select className="w-full rounded-md border bg-background px-3 py-2" value={selected} onChange={e => setSelected(e.target.value)}>{value.input.scopes.map(s => <option key={s.id} value={s.id}>{s.budget_owner_id} · {s.year} · {categories[s.category]} · {s.id}</option>)}</select></label>
    <CheckDetails key={value.review_sha256+selected} value={value} checks={checks} />
    <details className="rounded-xl border p-4"><summary className="cursor-pointer text-sm font-medium">Kaynak kayıtları göster</summary>{value.evidence.map(r => <div key={r.id} className="mt-4"><p className="break-all text-xs font-semibold">{r.id}</p><pre className="mt-2 overflow-x-auto whitespace-pre-wrap break-all text-xs leading-6 text-muted-foreground">{JSON.stringify(r.record, null, 2)}</pre></div>)}</details>
    <details className="rounded-xl border p-4"><summary className="cursor-pointer text-sm font-medium">Kaynak sürümü ve kontrol sınırları</summary><p className="mt-3 text-sm">Seçili Tebliğ desteği: {value.source.effective_from} – {value.source.verified_through}</p><ul className="mt-3 list-disc space-y-2 pl-5 text-xs leading-6">{value.limitations.map(t => <li key={t}>{t}</li>)}</ul>{Object.entries(value.source.documents).map(([id,d]) => <a key={id} href={d.url} target="_blank" rel="noreferrer" className="mt-3 block break-all text-xs underline">Resmî kaynak · {id}</a>)}</details>
  </section>
}
