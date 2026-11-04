import { useState } from 'react'
import { Pagination } from '@/components/primitives'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import type { ReviewResult } from '@/lib/procurement-legal'
import { RECORD_FIELDS, RECORD_TABLES, recordValue } from '@/lib/procurement-records'
import { MODEL_NAMES } from '@/lib/procurement-workspace'

type Evidence = ReviewResult['evidence']
export function EvidenceRecords({ records }: { records: Evidence }) {
  const [query, setQuery] = useState(''), [table, setTable] = useState(''), [page, setPage] = useState(1)
  const tables = [...new Set(records.map(r => r.source_record?.table ?? r.table))]
  const filtered = records.filter(r => (!table || (r.source_record?.table ?? r.table) === table)
    && (!query.trim() || JSON.stringify(r.source_record ?? r.record).toLocaleLowerCase('tr-TR').includes(query.trim().toLocaleLowerCase('tr-TR'))))
  const current = Math.min(page, Math.max(1, Math.ceil(filtered.length/10)))
  return <div className="space-y-3" data-testid="evidence-records">
    {records.length > 1 && <div className="grid gap-3 sm:grid-cols-2"><label className="space-y-1 text-xs font-medium">Kaynak kayıtlarda ara<Input aria-label="Kaynak kayıtlarda ara" maxLength={120} value={query} onChange={e => { setQuery(e.target.value); setPage(1) }} /></label><label className="space-y-1 text-xs font-medium">Kayıt türü<select aria-label="Kaynak kayıt türü" className="w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm" value={table} onChange={e => { setTable(e.target.value); setPage(1) }}><option value="">Tüm kayıtlar</option>{tables.map(t => <option key={t} value={t}>{RECORD_TABLES[t] ?? t.replaceAll('_', ' ')}</option>)}</select></label></div>}
    {filtered.slice((current-1)*10, current*10).map(r => {
      const source = r.source_record, sourceTable = source?.table ?? r.table, fields = source?.fields ?? r.record
      return <details key={r.id} className="rounded-lg border p-4" data-testid="evidence-record"><summary className="cursor-pointer break-all text-sm font-medium">{RECORD_TABLES[sourceTable] ?? sourceTable.replaceAll('_', ' ')} · {String(source?.id ?? r.record.id)}{source && <Badge variant="outline" className="ml-2">{source.role === 'primary' ? 'Ana kayıt' : 'Bağlantı / aday kayıt'}</Badge>}</summary>{source && source.role !== 'primary' && <p className="mt-3 text-xs leading-relaxed text-muted-foreground">İşlem bağlantısını incelemek için getirildi; bulguyu doğruladığı ayrıca incelenmelidir.</p>}<dl className="mt-4 grid gap-3 sm:grid-cols-2">{Object.entries(fields).filter(([, v]) => v !== null && v !== '').map(([key, value]) => <div key={key} className="min-w-0"><dt className="mb-1 text-xs text-muted-foreground">{RECORD_FIELDS[key] ?? key.replaceAll('_', ' ')}</dt><dd className="break-all text-sm">{recordValue(key, value, sourceTable)}</dd></div>)}</dl></details>
    })}
    {!filtered.length && <p className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">Bu filtreyle kaynak kaydı bulunamadı.</p>}
    {filtered.length > 10 && <Pagination page={current} pageSize={10} total={filtered.length} onPage={setPage} />}
  </div>
}

export function ProcurementRecordPanel({ result }: { result: ReviewResult }) {
  const [open, setOpen] = useState(false)
  const model = result.model_review
  return <section className="space-y-3">
    {model && <div className="rounded-xl border bg-card p-4" data-testid="model-decision-summary"><h3 className="text-sm font-semibold">Model değerlendirmesi</h3><p className="mt-2 text-sm">{MODEL_NAMES[model.system1.predicted_class]} · {model.decision_status === 'insufficient_evidence' ? 'Model değerlendiremedi' : model.system1.target_alarm ? 'Hedef alarm var' : 'Hedef alarm yok'}</p><p className="mt-2 text-xs leading-relaxed text-muted-foreground">{model.primary_record_count} ana kayıt · {model.record_count-model.primary_record_count} bağlantılı kayıt. Geçmişin tamlığı doğrulanmadı; sınıf ve skor hukuki sonuç değildir.</p>{model.retrieval_truncated.length > 0 && <div className="mt-3 rounded-md border border-amber-200 p-3 text-xs dark:border-amber-900" data-testid="retrieval-truncation"><p className="font-medium">Bazı tabloların yalnız bir bölümü getirildi</p>{model.retrieval_truncated.map(t => <p key={t.table} className="mt-1">{RECORD_TABLES[t.table] ?? t.table}: {t.available} kayıttan {t.returned} kayıt gösteriliyor.</p>)}</div>}</div>}
    {result.evidence.length > 0 && <details className="rounded-xl border bg-card p-4" onToggle={e => setOpen(e.currentTarget.open)}><summary className="cursor-pointer text-sm font-medium">Kaynak kayıtları · {result.evidence.length}</summary>{open && <div className="mt-4 space-y-3"><p className="text-xs leading-relaxed text-muted-foreground">Bulgu üretilmese de getirilen kayıtları inceleyebilirsiniz. Ana kayıt ile bağlantı amacıyla getirilen adaylar ayrı işaretlenir.</p><EvidenceRecords records={result.evidence} /></div>}</details>}
  </section>
}
