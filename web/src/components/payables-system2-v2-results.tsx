import { useState } from 'react'

import { Loadable, Section } from '@/components/primitives'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { formatInteger, formatPercent } from '@/lib/format'

type Metric = { precision: number | null; recall: number | null; f1: number | null; tp: number; fp: number; fn: number; tn: number }
type Quality = { valid_answers: number; technical_failures: number; abstentions: number; claims: number; fact_linked_claims: number; referenced_records: number; semantic_validation: false; legal_validation: false }
type Source = { sample: Record<string, Metric>; population_estimates: Record<string, Metric>; changes: { recovered_targets: number; lost_targets: number; removed_false_alarms: number; new_false_alarms: number }; sample_records: number; explanation_quality: Quality }
type Report = { id: string; run_id: string; provider: string; model: string; arm: 'blind' | 'assisted'; role: 'development' | 'record_holdout'; sample_size: number; valid_answers: number; status: string; synthetic: true; new_world_test: false; population_exact_llm: false; sources: Record<string, Source> }
type Reports = { version: string; status: string; reports: Report[] }
type CaseRow = { sample_id: string; cohort: string; identity: string | number; baseline_class: string | null; llm_class: string | null; hybrid_class: string | null; actual_class?: string | null; changed?: boolean; explanation_available?: boolean }
type Cases = { rows: CaseRow[]; total: number }
type Claim = { statement: string; fact_ids: string[]; evidence_aliases: string[]; policy_ids: string[] }
type Verdict = { classification: string; summary: string; claims: Claim[]; counterevidence: Claim[]; missing_information: string[]; recommended_actions: string[] }
type EvidenceRecord = { evidence_alias: string; table: string; record_id: string; role: string; fields: Record<string, unknown> }
type ComputedFact = { id: string; kind: string; value: unknown; unit: string | null; evidence_aliases: string[]; description: string }
type PolicyCard = { id: string; title: string; text: string; source_kind: string }
type Reliability = { mode: 'validated_llm' | 'template_fallback' | 'template_only'; reason: string; attempts: number; semantic_validation: false; legal_validation: false; checks: string[] }
export type Detail = { version: string; sample: CaseRow; verdict: Verdict | null; fusion: { classification: string; changed: boolean; reason: string }; reliability?: Reliability; evidence: { records: EvidenceRecord[]; computed_facts: ComputedFact[]; search_coverage: Record<string, unknown>; policy_cards: PolicyCard[] } }
type Provider = 'ollama' | 'evren' | 'template'

const VERSION = 'payables_system2_v2'
const pct = (value: number | null) => value == null ? 'Hesaplanamadı' : formatPercent(value, 2)
const count = (value: number, estimates: boolean) => value.toLocaleString('tr-TR', { maximumFractionDigits: estimates ? 1 : 0 })
const SOURCES: Record<string, string> = { synb2b: 'SynB2B · fatura işlem geçmişi', finrca: 'FinRCA · mutabakat vakaları' }
const SOURCE_NOTES: Record<string, string> = {
  synb2b: 'SynB2B sentetik işlem geçmişidir; gerçek şirket defteri veya bağımsız yeni test değildir.',
  finrca: 'FinRCA başlangıç kaydı verilmiş sentetik mutabakat vakalarıdır; tüm şirket defteri değildir.',
}
const ARMS: Record<string, string> = { blind: 'Model kör', assisted: 'ML hipotezi destekli' }
const ROLES: Record<string, string> = { development: 'Geliştirme kayıtları', record_holdout: 'Ayrılmış kayıt testi' }
const OUTCOMES: Record<string, string> = { all: 'Bütün vakalar', changed: 'Kararı değişenler', missed: 'Kaçırılan hedefler' }
const CLASSES: Record<string, string> = {
  normal: 'Normal / geçerli istisna', invoice_repeat: 'Fatura tekrarı', payment_validity: 'Ödeme geçerliliği ve tekrarı',
  payment_balance: 'Fatura–ödeme bakiyesi', account_matching: 'Satıcı hesabı ve ödeme eşleşmesi',
  outside: 'Kapsam dışı anomali', insufficient_evidence: 'Yetersiz kanıt',
}
const METHODS: Record<string, string> = {
  ml: 'Makine öğrenmesi · V3', llm: 'Yalnız LLM', hybrid: 'Birleşik sistem · ML + LLM', rescue_only: 'Birleşik sistem · alarm kapatmadan',
}
const PROVIDERS: Record<string, string> = { ollama: 'Yerel model · Ollama', evren: 'EVREN · ücretsiz API' }
const FACT_KINDS: Record<string, string> = {
  amount: 'Tutar', amount_ratio: 'Tutar oranı', balance: 'Bakiye', days_overdue: 'Gecikme · gün',
  days_late: 'Gecikme · gün', duplicate_payment: 'Mükerrer ödeme', near_amount: 'Yakın tutar',
  same_amount: 'Aynı tutar', payment_after_due: 'Vade sonrası ödeme', payment_count: 'Ödeme sayısı',
  record_count: 'Kayıt sayısı', date_gap: 'Tarih aralığı · gün',
}
const FIELD_LABELS: Record<string, string> = {
  record_id: 'Kayıt kimliği', table: 'Tablo', role: 'Rol', amount: 'Tutar', currency: 'Para birimi',
  invoice_id: 'Fatura kimliği', invoice_no: 'Fatura no', invoice_date: 'Fatura tarihi', due_date: 'Vade tarihi',
  payment_date: 'Ödeme tarihi', supplier: 'Satıcı', supplier_id: 'Satıcı kimliği', vendor: 'Satıcı',
  vendor_id: 'Satıcı kimliği', buyer: 'Alıcı', buyer_id: 'Alıcı kimliği', customer: 'Müşteri',
  customer_id: 'Müşteri kimliği', bank_account: 'Banka hesabı', iban: 'IBAN', account: 'Hesap',
  account_no: 'Hesap no', status: 'Durum', payment_status: 'Ödeme durumu', description: 'Açıklama',
  note: 'Not', quantity: 'Miktar', unit_price: 'Birim tutar', tax: 'Vergi', tax_amount: 'Vergi tutarı',
  total: 'Toplam', total_amount: 'Toplam tutar', paid_amount: 'Ödenen tutar', balance: 'Bakiye',
  remaining_amount: 'Kalan tutar', reference: 'Referans', ref: 'Referans', date: 'Tarih',
  created_at: 'Oluşturulma', updated_at: 'Güncelleme', transaction_id: 'İşlem kimliği',
  payment_id: 'Ödeme kimliği', purchase_order: 'Satın alma siparişi', po_number: 'Sipariş no',
  delivery_date: 'Teslim tarihi', goods_receipt: 'Mal kabul', gl_account: 'Muhasebe hesabı',
  company: 'Şirket', company_id: 'Şirket kimliği', department: 'Departman', cost_center: 'Masraf merkezi',
  invoice_total: 'Fatura toplamı', invoice_number: 'Fatura numarası', payment_amount: 'Ödeme tutarı',
  payment_currency: 'Ödeme para birimi', allocated_amount: 'Tahsis edilen tutar', settlement_status: 'Mutabakat durumu',
  bank_account_id: 'Kullanılan hesap kimliği', bank_account_token: 'Satıcının kayıtlı hesabı', supplier_bank_account: 'Satıcı banka hesabı',
  payment_reference: 'Ödeme referansı', reference_number: 'Referans numarası', transaction_type: 'İşlem türü',
  bank_transaction_id: 'Banka hareketi kimliği', counterparty_token: 'Karşı taraf hesabı', direction: 'Hareket yönü',
  changed_at: 'Değişiklik zamanı', field_changed: 'Değiştirilen alan', old_value: 'Önceki değer', new_value: 'Yeni değer',
  source_transaction_id: 'Kaynak işlem kimliği', journal_id: 'Yevmiye kimliği', journal_line_id: 'Yevmiye satırı',
  posted_date: 'Kayıt tarihi', payment_terms_days: 'Vade süresi (gün)', timestamp: 'Kaynak zaman değeri',
  is_repeat: 'Tekrar mı', is_duplicate: 'Mükerrer mi', days_overdue: 'Gecikme · gün',
  match_status: 'Eşleşme durumu', approval_status: 'Onay durumu', approver: 'Onaylayan',
}
const cell = 'px-3 py-3 text-left align-top text-sm'
const head = 'px-3 py-2 text-left text-xs font-medium text-muted-foreground'
const selectClass = 'min-w-0 rounded-md border bg-background px-3 py-2 text-sm'

const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value)
const isStrings = (value: unknown): value is string[] => Array.isArray(value) && value.every((item) => typeof item === 'string')
const isMetric = (value: unknown): value is Metric => isRecord(value)
  && (value.precision === null || typeof value.precision === 'number')
  && (value.recall === null || typeof value.recall === 'number')
  && (value.f1 === null || typeof value.f1 === 'number')
  && [value.tp, value.fp, value.fn, value.tn].every((item) => typeof item === 'number')
const isQuality = (value: unknown): value is Quality => isRecord(value)
  && [value.valid_answers, value.technical_failures, value.abstentions, value.claims, value.fact_linked_claims, value.referenced_records].every((item) => typeof item === 'number')
  && value.semantic_validation === false && value.legal_validation === false
const isSource = (value: unknown): value is Source => {
  if (!isRecord(value)) return false
  const sample = value.sample
  const population = value.population_estimates
  const changes = value.changes
  if (!isRecord(sample) || !isRecord(population) || !isRecord(changes)) return false
  if (!isQuality(value.explanation_quality) || typeof value.sample_records !== 'number') return false
  if (!['ml', 'llm', 'hybrid'].every((key) => isMetric(sample[key]) && isMetric(population[key]))) return false
  if (![changes.recovered_targets, changes.lost_targets, changes.removed_false_alarms, changes.new_false_alarms].every((item) => typeof item === 'number')) return false
  return Object.entries(sample).every(([key, metric]) => key !== 'rescue_only' || isMetric(metric)) && Object.entries(population).every(([key, metric]) => key !== 'rescue_only' || isMetric(metric))
}
const isReport = (value: unknown): value is Report => isRecord(value)
  && typeof value.id === 'string' && typeof value.run_id === 'string' && typeof value.provider === 'string' && typeof value.model === 'string'
  && (value.arm === 'blind' || value.arm === 'assisted') && (value.role === 'development' || value.role === 'record_holdout')
  && typeof value.sample_size === 'number' && typeof value.valid_answers === 'number' && typeof value.status === 'string'
  && value.synthetic === true && value.new_world_test === false && value.population_exact_llm === false
  && isRecord(value.sources) && Object.keys(value.sources).some((key) => key === 'synb2b' || key === 'finrca')
  && Object.entries(value.sources).every(([key, source]) => (key === 'synb2b' || key === 'finrca') && isSource(source))
const isReports = (value: unknown): value is Reports => isRecord(value) && value.version === VERSION && Array.isArray(value.reports) && value.reports.every(isReport)
const isClaim = (value: unknown): value is Claim => isRecord(value) && typeof value.statement === 'string' && isStrings(value.fact_ids) && isStrings(value.evidence_aliases) && isStrings(value.policy_ids)
const isCaseRow = (value: unknown): value is CaseRow => isRecord(value) && typeof value.sample_id === 'string' && typeof value.cohort === 'string' && ['string', 'number'].includes(typeof value.identity)
  && [value.baseline_class, value.llm_class, value.hybrid_class].every((item) => item == null || typeof item === 'string')
  && (value.actual_class == null || typeof value.actual_class === 'string')
const isCases = (value: unknown): value is Cases => isRecord(value) && Array.isArray(value.rows) && value.rows.every(isCaseRow) && typeof value.total === 'number'
const isDetail = (value: unknown): value is Detail => {
  if (!isRecord(value) || typeof value.version !== 'string' || !(value.version === VERSION || value.version === 'payables_system2_v3' || value.version === 'payables_system2_controlled_v1' || value.version.startsWith(`${VERSION}_`))) return false
  if (!isCaseRow(value.sample) || !isRecord(value.fusion)) return false
  if (value.version === 'payables_system2_v3' || value.version === 'payables_system2_controlled_v1') {
    const reliability = value.reliability
    if (!isRecord(reliability) || !['validated_llm', 'template_fallback', 'template_only'].includes(String(reliability.mode))
      || typeof reliability.reason !== 'string' || typeof reliability.attempts !== 'number' || !isStrings(reliability.checks)
      || reliability.semantic_validation !== false || reliability.legal_validation !== false) return false
  }
  if (typeof value.fusion.classification !== 'string' || typeof value.fusion.changed !== 'boolean' || typeof value.fusion.reason !== 'string') return false
  if (value.verdict !== null) {
    const verdict = value.verdict
    if (!isRecord(verdict) || typeof verdict.classification !== 'string' || typeof verdict.summary !== 'string') return false
    if (!Array.isArray(verdict.claims) || !verdict.claims.every(isClaim) || !Array.isArray(verdict.counterevidence) || !verdict.counterevidence.every(isClaim)) return false
    if (!isStrings(verdict.missing_information) || !isStrings(verdict.recommended_actions)) return false
  }
  const evidence = value.evidence
  if (!isRecord(evidence) || !isRecord(evidence.search_coverage)) return false
  if (!Array.isArray(evidence.records) || !evidence.records.every((record) => isRecord(record) && typeof record.evidence_alias === 'string' && typeof record.table === 'string' && typeof record.record_id === 'string' && typeof record.role === 'string' && isRecord(record.fields))) return false
  if (!Array.isArray(evidence.computed_facts) || !evidence.computed_facts.every((fact) => isRecord(fact) && typeof fact.id === 'string' && typeof fact.kind === 'string' && (fact.unit == null || typeof fact.unit === 'string') && typeof fact.description === 'string' && isStrings(fact.evidence_aliases))) return false
  return Array.isArray(evidence.policy_cards) && evidence.policy_cards.every((card) => isRecord(card) && typeof card.id === 'string' && typeof card.title === 'string' && typeof card.text === 'string' && typeof card.source_kind === 'string')
}

function showValue(value: unknown, depth = 0): string {
  if (value == null) return '—'
  if (typeof value === 'number') return value.toLocaleString('tr-TR', { maximumFractionDigits: 3 })
  if (typeof value === 'boolean') return value ? 'Evet' : 'Hayır'
  if (typeof value === 'string') return value
  if (depth > 1) return 'Ayrıntılı değer'
  if (Array.isArray(value)) return `${value.slice(0, 6).map((item) => showValue(item, depth + 1)).join(', ')}${value.length > 6 ? ' …' : ''}`
  const entries = Object.entries(value).slice(0, 6)
  return `${entries.map(([key, item]) => `${fieldLabel(key)}: ${showValue(item, depth + 1)}`).join(' · ')}${Object.keys(value).length > 6 ? ' …' : ''}`
}
const fieldLabel = (key: string) => FIELD_LABELS[key] ?? key.replaceAll('_', ' ')
function factText(fact: ComputedFact): string {
  const v = isRecord(fact.value) ? fact.value : {}
  const text = (key: string) => showValue(v[key])
  if (fact.kind === 'invoice_allocation_balance') return `Fatura ${text('invoice_total')} ${text('currency')}; tahsis toplamı ${text('allocated_total')}; kalan ${text('residual')}. Yerel tahsis kapsamı: ${v.all_allocations_returned ? 'tam' : 'eksik/bilinmiyor'}; aynı para birimi: ${text('same_currency')}.`
  if (fact.kind === 'payment_bank_comparison') return `ERP ödemesi ${text('payment_amount')}; banka hareketi ${text('bank_amount')}; ERP eksi banka farkı ${text('difference')} ${fact.unit ?? ''}. Aynı para birimi: ${text('same_currency')}; banka durumu: ${text('bank_status')}.`
  if (fact.kind === 'payment_account_at_date') return `${text('payment_date')} tarihindeki ödeme hesabı, geçmişten türetilen satıcı hesabıyla ${v.matches_observed_effective_account === true ? 'eşleşiyor' : v.matches_observed_effective_account === false ? 'eşleşmiyor' : 'karşılaştırılamıyor'}. İncelenen hesap değişikliği: ${text('account_history_events')}.`
  if (fact.kind === 'transaction_comparison' || fact.kind === 'invoice_candidate_comparison') return `Gözlenen tutar farkı %${text('relative_amount_difference_pct')}; zaman aralığı ${text('elapsed_days')} gün.${fact.kind === 'transaction_comparison' ? ` Aynı alıcı: ${text('same_buyer')}; aynı satıcı: ${text('same_supplier')}.` : ` Aynı fatura numarası: ${text('same_invoice_number')}.`} Benzerlik, kesin mükerrer belge kanıtı değildir.`
  if (fact.kind === 'payment_invoice_links') return `Tahsis kaydı: ${text('allocation_rows')}; bulunan bağlı fatura: ${text('linked_invoices_found')}; iptal edilmiş fatura: ${text('cancelled_invoice_count')}. Ödeme durumu: ${text('settlement_status')}.`
  if (fact.kind === 'supplier_bank_history') return `Satıcının geçmiş hesap gözlemleri: ${showValue(fact.value)}.`
  return `${FACT_KINDS[fact.kind] ?? fact.kind.replaceAll('_', ' ')}: ${showValue(fact.value)}${fact.unit ? ` ${fact.unit}` : ''}`
}

function ClassBadge({ value }: { value: string | null | undefined }) {
  if (!value) return <span className="text-sm text-muted-foreground">Bilinmiyor</span>
  const variant = value === 'normal' ? 'secondary' : value === 'outside' ? 'destructive' : value === 'insufficient_evidence' ? 'outline' : 'default'
  return <Badge variant={variant} title={value}>{CLASSES[value] ?? value.replaceAll('_', ' ')}</Badge>
}

function MethodName({ method, arm }: { method: string; arm: string }) {
  if (method === 'llm') return <>{arm === 'assisted' ? 'LLM görüşü · ML hipoteziyle' : 'Model kör · LLM'}</>
  return <>{METHODS[method] ?? method}</>
}

function RecordFields({ record }: { record: EvidenceRecord }) {
  return <div className="mt-2 rounded-md border bg-muted/30 p-3">
    <p className="text-xs text-muted-foreground">{record.table} · {record.record_id} · {record.role}</p>
    <dl className="mt-2 grid gap-x-4 gap-y-2 sm:grid-cols-2">{Object.entries(record.fields).map(([key, value]) => <div key={key} className="min-w-0"><dt className="text-xs text-muted-foreground">{fieldLabel(key)}</dt><dd className="break-words text-sm">{showValue(value)}</dd></div>)}</dl>
  </div>
}

function ClaimBlock({ claim, records, facts, policies, expanded, onExpand }: { claim: Claim; records: Map<string, EvidenceRecord>; facts: Map<string, ComputedFact>; policies: Map<string, PolicyCard>; expanded: string | null; onExpand: (alias: string) => void }) {
  return <li className="rounded-lg border p-3 text-sm">
    <p>{claim.statement}</p>
    <div className="mt-2 flex flex-wrap items-center gap-1.5">
      {claim.evidence_aliases.map((alias) => records.has(alias)
        ? <Button key={`alias-${alias}`} variant="outline" size="xs" onClick={() => onExpand(alias)} aria-expanded={expanded === alias}>{alias}</Button>
        : <Badge key={`alias-${alias}`} variant="destructive">Bilinmeyen kanıt: {alias}</Badge>)}
      {claim.fact_ids.map((id) => {
        const fact = facts.get(id)
        return <Badge key={`fact-${id}`} variant="outline" title={fact?.description ?? 'Hesaplanan değer bulunamadı'}>{fact ? `${fact.id} · ${factText(fact)}` : `${id} · hesaplanan değer yok`}</Badge>
      })}
      {claim.policy_ids.map((id) => <Badge key={`policy-${id}`} variant="secondary">{policies.get(id)?.title ?? id}</Badge>)}
    </div>
    {claim.evidence_aliases.map((alias) => expanded === alias && records.has(alias) ? <RecordFields key={`record-${alias}`} record={records.get(alias)!} /> : null)}
  </li>
}

export function VerdictView({ detail, arm }: { detail: Detail; arm: string }) {
  const [expanded, setExpanded] = useState<string | null>(null)
  const template = detail.reliability && detail.reliability.mode !== 'validated_llm'
  const records = new Map(detail.evidence.records.map((record) => [record.evidence_alias, record]))
  const facts = new Map(detail.evidence.computed_facts.map((fact) => [fact.id, fact]))
  const policies = new Map(detail.evidence.policy_cards.map((card) => [card.id, card]))
  const unknown = detail.verdict ? [...detail.verdict.claims, ...detail.verdict.counterevidence].flatMap((claim) => [
    ...claim.evidence_aliases.filter((alias) => !records.has(alias)).map((alias) => `kanıt ${alias}`),
    ...claim.fact_ids.filter((id) => !facts.has(id)).map((id) => `değer ${id}`),
    ...(claim.statement.match(/\bF\d{3}\b/g) ?? []).filter((id) => !claim.fact_ids.includes(id)).map((id) => `metinde ${id}, iddianın olgu listesinde yok`),
    ...(claim.statement.match(/\bR\d{3}\b/g) ?? []).filter((id) => !claim.evidence_aliases.includes(id)).map((id) => `metinde ${id}, iddianın kaynak listesinde yok`),
  ]) : []
  const toggle = (alias: string) => setExpanded((current) => current === alias ? null : alias)
  return <div className="space-y-4" data-testid="system2-v2-case">
    {detail.reliability && <section className="rounded-lg border bg-muted/30 p-4" data-testid="system2-reliability">
      <div className="flex flex-wrap items-center gap-2"><Badge variant={template ? 'secondary' : 'outline'}>{template ? 'Kaynak gözlemleri · şablon' : 'LLM · destek kontrollerini geçti'}</Badge><span className="text-xs text-muted-foreground">{detail.reliability.attempts} deneme</span></div>
      <p className="mt-2 text-sm">{detail.reliability.reason}</p>
      <p className="mt-1 text-xs text-muted-foreground">Bu kontroller açıklamanın anlam bakımından doğru olduğunu veya kesin nedenin bulunduğunu kanıtlamaz.</p>
    </section>}
    <dl className="grid grid-cols-2 gap-3 rounded-lg border p-3 sm:grid-cols-4">
      <div><dt className="text-xs text-muted-foreground">Temel ML</dt><dd className="mt-1"><ClassBadge value={detail.sample.baseline_class} /></dd></div>
      <div><dt className="text-xs text-muted-foreground">{template ? 'Şablon · tespit kararı üretmez' : arm === 'assisted' ? 'LLM görüşü · ML hipoteziyle' : 'Model kör · LLM'}</dt><dd className="mt-1"><ClassBadge value={detail.sample.llm_class} /></dd></div>
      <div><dt className="text-xs text-muted-foreground">Birleşik karar</dt><dd className="mt-1"><ClassBadge value={detail.sample.hybrid_class} /></dd></div>
      {detail.sample.actual_class != null && <div><dt className="text-xs text-muted-foreground">Gerçek sınıf</dt><dd className="mt-1"><ClassBadge value={detail.sample.actual_class} /></dd></div>}
    </dl>
    <section className="rounded-lg bg-muted p-3">
      <div className="flex flex-wrap items-center gap-2"><h3 className="font-medium">Birleşim kararı</h3><ClassBadge value={detail.fusion.classification} /><Badge variant="outline">{detail.fusion.changed ? 'Temel karar değişti' : 'Temel karar korundu'}</Badge></div>
      <p className="mt-1 text-sm">{detail.fusion.reason}</p>
    </section>
    {unknown.length > 0 && <p role="alert" className="rounded-lg border border-destructive/40 p-3 text-sm text-destructive">Metindeki bazı atıflar listelenen kanıtlarla eşleşmiyor ({[...new Set(unknown)].join(', ')}). İlgili iddiaları doğrulanmış kabul etmeden kaynak ve hesapları karşılaştırın. Bu metin kontrolü, rapordaki yapısal atıf sayımlarından ayrıdır.</p>}
    {detail.verdict ? <>
      <section className="rounded-lg border p-4">
        <div className="flex flex-wrap items-center gap-2"><ClassBadge value={detail.verdict.classification} /><Badge variant="outline">{template ? 'Kodla üretilmiş kaynak özeti' : 'LLM gerekçesi · kanıta bağlı'}</Badge></div>
        <p className="mt-2 text-sm">{detail.verdict.summary}</p>
      </section>
      <section><h3 className="mb-2 font-medium">Kanıta bağlı iddialar</h3>
        {detail.verdict.claims.length ? <ul className="space-y-2">{detail.verdict.claims.map((claim, index) => <ClaimBlock key={index} claim={claim} records={records} facts={facts} policies={policies} expanded={expanded} onExpand={toggle} />)}</ul> : <p className="text-sm text-muted-foreground">Bu kayıt için iddia üretilmemiş.</p>}
      </section>
      <section><h3 className="mb-2 font-medium">Karşı kanıt</h3>
        {detail.verdict.counterevidence.length ? <ul className="space-y-2">{detail.verdict.counterevidence.map((claim, index) => <ClaimBlock key={index} claim={claim} records={records} facts={facts} policies={policies} expanded={expanded} onExpand={toggle} />)}</ul> : <p className="text-sm text-muted-foreground">Karşı kanıt kaydı yok.</p>}
      </section>
      <div className="grid gap-4 sm:grid-cols-2">
        <section><h3 className="mb-2 font-medium">Eksik bilgi</h3>{detail.verdict.missing_information.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{detail.verdict.missing_information.map((item, index) => <li key={index}>{item}</li>)}</ul> : <p className="text-sm text-muted-foreground">Eksik bilgi bildirilmedi.</p>}</section>
        <section><h3 className="mb-2 font-medium">Sonraki kontroller</h3>{detail.verdict.recommended_actions.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{detail.verdict.recommended_actions.map((item, index) => <li key={index}>{item}</li>)}</ul> : <p className="text-sm text-muted-foreground">Öneri yok.</p>}</section>
      </div>
    </> : <p className="rounded-lg border p-3 text-sm">Bu kayıt için kanıta bağlı LLM gerekçesi üretilmemiş. Birleşim kararı ve kaynak kayıtlar gösteriliyor; iddia uydurulmadı.</p>}
    <details className="rounded-lg border p-3">
      <summary className="cursor-pointer text-sm font-medium">Kodla doğrulanan gözlemler · {detail.evidence.computed_facts.length}</summary>
      <p className="mt-2 text-xs text-muted-foreground">Bu gözlemler kaynak alanlarından hesaplanır. LLM açıklamasını karşılaştırmak için kullanılabilir; tek başına hata veya hile hükmü değildir.</p>
      <ul className="mt-2 space-y-2">{detail.evidence.computed_facts.map((fact) => <li key={fact.id} className="rounded-md border p-2 text-sm"><span className="font-medium">{fact.id}</span> · {factText(fact)}<div className="mt-1 flex flex-wrap gap-1">{fact.evidence_aliases.map((alias) => <Button key={alias} variant="outline" size="sm" onClick={() => toggle(alias)} aria-expanded={expanded === alias}>{alias} kaynağı</Button>)}</div>{fact.evidence_aliases.map((alias) => expanded === alias && records.has(alias) ? <RecordFields key={alias} record={records.get(alias)!} /> : null)}</li>)}</ul>
    </details>
    <details className="rounded-lg border p-3">
      <summary className="cursor-pointer text-sm font-medium">Kanıt kayıtları · {detail.evidence.records.length}</summary>
      <p className="mt-2 text-xs text-muted-foreground">Kimlikler yalnız kayıtları bağlamak içindir. Aşağıdaki alanlar kaynak kaydın kendi değerleridir.</p>
      <div className="mt-2 space-y-2">{detail.evidence.records.map((record) => <details key={record.evidence_alias} className="rounded-md border p-2"><summary className="cursor-pointer text-sm"><span className="font-medium">{record.evidence_alias}</span> · {record.table} · {record.record_id}</summary><RecordFields record={record} /></details>)}</div>
    </details>
    <details className="rounded-lg border p-3">
      <summary className="cursor-pointer text-sm font-medium">Arama kapsamı ve politika kartları</summary>
      {Object.keys(detail.evidence.search_coverage).length > 0 && <dl className="mt-2 grid gap-2 sm:grid-cols-2">{Object.entries(detail.evidence.search_coverage).map(([key, value]) => <div key={key}><dt className="text-xs text-muted-foreground">{fieldLabel(key)}</dt><dd className="break-words text-sm">{showValue(value)}</dd></div>)}</dl>}
      {detail.evidence.policy_cards.map((card) => <div key={card.id} className="mt-3 rounded-md border p-2"><p className="text-sm font-medium">{card.title}</p><p className="mt-1 text-sm">{card.text}</p><p className="mt-1 text-xs text-muted-foreground">{card.source_kind} · {card.id}</p></div>)}
    </details>
  </div>
}

async function requestReview(row: CaseRow, provider: Provider): Promise<Detail> {
  const response = await fetch('/api/payables-system2-controlled/review', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ cohort: row.cohort, identity: row.identity, provider }),
  })
  const payload: unknown = await response.json().catch(() => undefined)
  if (!response.ok) throw new Error(isRecord(payload) && typeof payload.detail === 'string' ? payload.detail : `Yeni açıklama isteği başarısız (${response.status}).`)
  if (!isDetail(payload)) throw new Error('Yeni açıklama yanıtının veri yapısı doğrulanamadı.')
  if (payload.sample.sample_id !== row.sample_id) throw new Error('Yeni açıklama seçilen vakayla eşleşmiyor.')
  return payload
}

export function ManualReview({ row }: { row: CaseRow }) {
  const [provider, setProvider] = useState<Provider>('ollama')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [manual, setManual] = useState<Detail | null>(null)
  const run = async () => {
    setBusy(true); setError(null); setManual(null)
    try { setManual(await requestReview(row, provider)) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Yeni açıklama alınamadı.') }
    finally { setBusy(false) }
  }
  return <section className="rounded-lg border border-dashed p-4">
    <div className="flex flex-wrap items-center gap-2"><h3 className="font-medium">Güncel açıklama · kaynak destek kontrolü</h3><Badge variant="secondary">İsteğe bağlı</Badge></div>
    <p className="mt-2 text-sm">Yalnız butona basınca çalışır. LLM yanıtındaki atıf, sayı ve tarihler kaynaklarıyla karşılaştırılır; gerekirse bir düzeltme denemesi yapılır. Doğrulanamayan yanıtta kaynak gözlemlerine dönülür. Bu inceleme ölçülmüş rapora eklenmez.</p>
    <div className="mt-3 flex flex-wrap items-end gap-2">
      <label className="flex flex-col gap-1 text-sm">Açıklama sağlayıcısı<select className={selectClass} value={provider} onChange={(event) => { setProvider(event.target.value as Provider); setManual(null); setError(null) }} aria-label="Yeni açıklama sağlayıcısı"><option value="ollama">Yerel model · Ollama</option><option value="evren">EVREN · ücretsiz API</option><option value="template">Yalnız kaynak özeti · model çağrısı yok</option></select></label>
      <Button variant="outline" onClick={() => void run()} disabled={busy} aria-busy={busy || undefined}>{busy ? 'Açıklama isteniyor…' : provider === 'template' ? 'Kaynak özetini göster' : provider === 'ollama' ? 'Yeni yerel açıklama iste' : 'EVREN ile yeni açıklama iste'}</Button>
    </div>
    <p className="mt-2 text-xs text-muted-foreground">Yerel seçenek bu makinedeki modeli kullanır. EVREN seçilirse kimlikleri maskelenmiş kanıt özeti ücretsiz API'ye gönderilir; anahtar sunucuda tutulur.</p>
    {error && <p role="alert" className="mt-3 rounded-lg border border-destructive/40 p-3 text-sm text-destructive">{error}</p>}
    {manual && <div className="mt-4 rounded-lg border p-3"><Badge variant="outline">Güncel açıklama · ölçülen rapora dahil değil</Badge><div className="mt-3"><VerdictView detail={manual} arm="assisted" /></div></div>}
  </section>
}

function CaseDetail({ report, row, onClose }: { report: Report; row: CaseRow; onClose: () => void }) {
  const url = `/api/payables-system2-v2/case/${encodeURIComponent(report.id)}/${encodeURIComponent(row.sample_id)}`
  const state = useApi<Detail>(url)
  const mismatch = state.data && (!isDetail(state.data) || state.data.sample.sample_id !== row.sample_id)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('Vaka gerekçesi seçilen kayıtla uyuşmuyor veya veri doğrulanamadı.') : state.error }
  return <Section title="Seçili vaka · kanıta dayalı gerekçe" description={`${row.sample_id} · ${row.cohort} · ölçülen sonuç salt okunur`} action={<Button variant="outline" size="sm" onClick={onClose}>Kapat</Button>}>
    <Loadable state={checked} rows={5}>{(detail) => <VerdictView detail={detail} arm={report.arm} />}</Loadable>
    <div className="mt-4"><ManualReview row={row} /></div>
  </Section>
}

function CaseBrowser({ report, source }: { report: Report; source: string }) {
  const [outcome, setOutcome] = useState('all')
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState<CaseRow | null>(null)
  const state = useApi<Cases>(`/api/payables-system2-v2/cases?report_id=${encodeURIComponent(report.id)}&source=${encodeURIComponent(source)}&outcome=${outcome}`)
  const mismatch = state.data && !isCases(state.data)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('Vaka listesi doğrulanamadı.') : state.error }
  return <div className="space-y-4" data-testid="system2-v2-cases">
    <div className="flex flex-wrap items-end justify-between gap-3">
      <label className="flex min-w-52 flex-col gap-1 text-sm">Vaka filtresi<select className={selectClass} value={outcome} onChange={(event) => { setOutcome(event.target.value); setSelected(null); setPage(0) }} aria-label="Vaka sonucu filtresi">{Object.entries(OUTCOMES).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <div className="flex flex-wrap gap-2"><Badge variant="secondary">Normal</Badge><Badge variant="outline">Yetersiz kanıt</Badge><Badge variant="destructive">Kapsam dışı</Badge></div>
    </div>
    <p className="text-xs text-muted-foreground">Her vakada kaynak kanıtları açılabilir. LLM yanıtı doğrulanamadıysa gerekçe yerine bu durum gösterilir; yeni açıklama ayrıca istenebilir.</p>
    <Loadable state={checked} rows={5}>{(data) => <div className="space-y-3">
      <Badge variant="outline">{formatInteger(data.total)} vaka</Badge>
      <div className="overflow-x-auto"><table className="w-full min-w-[54rem]"><thead><tr className="border-b"><th className={head}>Kayıt</th><th className={head}>Temel ML</th><th className={head}>{report.arm === 'assisted' ? 'LLM görüşü · ML hipoteziyle' : 'Model kör · LLM'}</th><th className={head}>Birleşik karar</th><th className={head}>Gerçek sınıf</th><th className={head}>Değişim</th><th className={head}>Gerekçe</th></tr></thead>
        <tbody className="divide-y">{data.rows.slice(page * 8, (page + 1) * 8).map((row) => <tr key={`${row.cohort}:${row.sample_id}`}>
          <td className={cell}><span className="block font-medium">{row.sample_id}</span><span className="block text-xs text-muted-foreground">{row.identity} · {row.cohort}</span></td>
          <td className={cell}><ClassBadge value={row.baseline_class} /></td><td className={cell}><ClassBadge value={row.llm_class} /></td><td className={cell}><ClassBadge value={row.hybrid_class} /></td><td className={cell}><ClassBadge value={row.actual_class} /></td>
          <td className={cell}>{row.changed ? <Badge variant="secondary">Değişti</Badge> : <span className="text-muted-foreground">Değişmedi</span>}</td>
          <td className={cell}><Button variant="outline" size="sm" onClick={() => setSelected(row)}>{row.explanation_available ? 'Gerekçeyi incele' : 'Kanıtları incele'}</Button></td>
        </tr>)}</tbody></table></div>
      {data.rows.length === 0 && <p className="p-3 text-sm text-muted-foreground">Bu filtrede vaka yok.</p>}
      {data.rows.length > 8 && <div className="flex items-center justify-end gap-3"><Button variant="outline" size="sm" disabled={page === 0} onClick={() => { setPage(page - 1); setSelected(null) }}>Önceki vakalar</Button><span className="text-xs text-muted-foreground">{page + 1} / {Math.ceil(data.rows.length / 8)}</span><Button variant="outline" size="sm" disabled={(page + 1) * 8 >= data.rows.length} onClick={() => { setPage(page + 1); setSelected(null) }}>Sonraki vakalar</Button></div>}
    </div>}</Loadable>
    {selected && <CaseDetail key={`${report.id}:${selected.sample_id}`} report={report} row={selected} onClose={() => setSelected(null)} />}
  </div>
}

function Completed({ reports }: { reports: Report[] }) {
  const [selected, setSelected] = useState(0)
  const [source, setSource] = useState('synb2b')
  const [estimates, setEstimates] = useState(false)
  const report = reports[selected] ?? reports[0]
  const available = Object.keys(report.sources).filter((key) => key === 'synb2b' || key === 'finrca')
  const activeSource = report.sources[source] ? source : (available[0] ?? '')
  const current = activeSource ? report.sources[activeSource] : undefined
  if (!current) return <p className="text-sm text-muted-foreground">Bu raporda doğrulanmış kaynak sonucu yok; sıfır sonuç gösterilmiyor.</p>
  const metrics = estimates ? current.population_estimates : current.sample
  const methods = ['ml', 'llm', 'hybrid', 'rescue_only'].filter((method) => metrics[method])
  const quality = current.explanation_quality
  return <div className="space-y-4" data-testid="system2-v2-results">
    <div className="flex flex-wrap gap-2"><Badge variant="outline">{report.model}</Badge><Badge variant="outline">{PROVIDERS[report.provider] ?? report.provider}</Badge><Badge>{ARMS[report.arm]}</Badge><Badge variant="secondary">{ROLES[report.role]}</Badge><Badge variant="secondary">Sentetik · yeni dünya testi değil</Badge></div>
    <div className="grid gap-3 sm:grid-cols-2">
      <label className="flex flex-col gap-1 text-sm">Rapor · sağlayıcı / kol<select className={selectClass} value={selected} onChange={(event) => { setSelected(Number(event.target.value)); setEstimates(false) }} aria-label="System 2 V2 raporu">{reports.map((item, index) => <option key={`${item.id}:${item.run_id}`} value={index}>{item.provider} · {ARMS[item.arm]} · {item.model} · {item.run_id}</option>)}</select></label>
      <label className="flex flex-col gap-1 text-sm">Veri kaynağı<select className={selectClass} value={activeSource} onChange={(event) => setSource(event.target.value)} aria-label="System 2 V2 veri kaynağı">{available.map((key) => <option key={key} value={key}>{SOURCES[key] ?? key}</option>)}</select></label>
    </div>
    <p className="text-sm">{report.arm === 'assisted' ? 'Bu kolda LLM, makine öğrenmesi hipotezini görür; sonuç “yalnız LLM” değildir.' : 'Bu kolda LLM, makine öğrenmesi hipotezini ve gerçek etiketi görmez; model kör koşuldadır.'} {current.sample_records} kaynak kayıt; {report.sample_size} örneklem; {report.valid_answers} yanıt şema/atıf kontrolünü geçti.</p>
    {report.status === 'failed' && <p role="status" className="rounded-lg border p-3 text-sm">Bu çalıştırmada geçerli LLM yanıtı alınamadı. Sonuç LLM başarısı olarak yorumlanamaz.</p>}
    <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={estimates} onChange={(event) => setEstimates(event.target.checked)} />Ağırlıklı örneklem tahminlerini göster · tam evren değil</label>
    <div className="overflow-x-auto"><table className="w-full min-w-[42rem]"><caption className="pb-2 text-left text-xs text-muted-foreground">{estimates ? 'Ağırlıklı evren tahminleri. Bu tam evren değildir; tüm kayıtlarda LLM çalıştırılmadı ve sayımlar tahminidir.' : 'Aynı örneklemdeki doğrudan sayımlar. Alarm ve inceleme grupları fazla örneklenmiş olabilir; evren dağılımı değildir.'}</caption><thead><tr className="border-b">{['Yöntem', 'Precision', 'Recall', 'F1', 'Yanlış alarm', 'Kaçırılan'].map((label) => <th className={head} key={label}>{label}</th>)}</tr></thead><tbody className="divide-y">{methods.map((method) => <tr key={method}><th scope="row" className={cell}><MethodName method={method} arm={report.arm} /></th><td className={cell}>{pct(metrics[method].precision)}</td><td className={cell}>{pct(metrics[method].recall)}</td><td className={cell}>{pct(metrics[method].f1)}</td><td className={cell}>{count(metrics[method].fp, estimates)}</td><td className={cell}>{count(metrics[method].fn, estimates)}</td></tr>)}</tbody></table></div>
    <p className="text-sm">Birleşik sistemin örneklemde ek yakaladığı hedef: {formatInteger(current.changes.recovered_targets)}; kaybettiği hedef: {formatInteger(current.changes.lost_targets)}; kaldırdığı yanlış alarm: {formatInteger(current.changes.removed_false_alarms)}; eklediği yanlış alarm: {formatInteger(current.changes.new_false_alarms)}.</p>
    <section><h3 className="mb-2 font-medium">Açıklama kalitesi · sayımlar</h3><dl className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
      {[['Şema/atıf kontrolünü geçen', quality.valid_answers], ['Teknik hata', quality.technical_failures], ['Çekimser', quality.abstentions], ['İddia', quality.claims], ['Olguya atıflı iddia', quality.fact_linked_claims], ['Atıf verilen kayıt', quality.referenced_records]].map(([label, value]) => <div key={label} className="rounded-lg border p-3"><dt className="text-xs text-muted-foreground">{label}</dt><dd className="text-lg font-semibold tabular-nums">{formatInteger(value as number)}</dd></div>)}
    </dl><p className="mt-2 text-xs text-muted-foreground">{formatInteger(quality.claims)} iddianın {formatInteger(quality.fact_linked_claims)} tanesi hesaplanan bir değer veya kayıt kimliğine bağlı. Bu bağ, açıklamanın doğru olduğunu tek başına kanıtlamaz.</p></section>
    <div className="flex flex-wrap gap-2"><Badge variant="outline">Anlamsal doğrulama: ölçülmedi</Badge><Badge variant="outline">Hukuki doğrulama: ölçülmedi</Badge></div>
    <p className="rounded-lg bg-muted p-3 text-xs leading-relaxed text-muted-foreground"><strong>Kaynak sınırı · {SOURCES[activeSource] ?? activeSource}.</strong> {SOURCE_NOTES[activeSource] ?? 'Kaynak sentetik olabilir.'} Bu bölüm yalnız bu kaynağı gösterir; kaynaklar birleştirilmedi. Bu çalışma önceden incelenmiş sentetik dünyalardan ayrılan kayıtlara aittir; bütün evrende LLM ölçümü yapılmamıştır. Anlamsal ve hukuki doğrulama ölçülmedi. Atıf kontrolü kayıt kimliğinin varlığını sınar; açıklamanın doğruluğunu tek başına doğrulamaz.</p>
    <CaseBrowser key={`${report.id}:${activeSource}`} report={report} source={activeSource} />
  </div>
}

export function PayablesSystem2V2Results() {
  const state = useApi<Reports>('/api/payables-system2-v2/reports')
  const mismatch = state.data && !isReports(state.data)
  const checked = { ...state, data: state.error || mismatch ? undefined : state.data, error: mismatch ? new Error('System 2 V2 rapor kapsamı doğrulanamadı.') : state.error }
  return <Section title="System 2 V2 · kanıta dayalı açıklama" description="Ölçülen LLM sonuçları ile kayıt düzeyindeki kanıta bağlı gerekçeyi birlikte gösterir. Yeni manuel açıklama yalnız seçili vakada ve açık istekle üretilir; ölçülen sonuçları değiştirmez.">
    <Loadable state={checked} rows={5}>{(data) => data.reports.length ? <Completed reports={data.reports} /> : <p className="rounded-lg border p-4 text-sm text-muted-foreground">System 2 V2 için henüz tamamlanmış bir ölçüm raporu yok. Sonuçlar tamamlanıp doğrulandığında burada gösterilir.</p>}</Loadable>
  </Section>
}
