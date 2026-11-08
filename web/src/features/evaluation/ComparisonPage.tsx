import { useEffect, useMemo, useState } from 'react'
import { toast } from 'sonner'
import { get as idbGet, set as idbSet } from 'idb-keyval'
import { GitCompare, FileUp, Download, FileSpreadsheet, ShieldAlert } from 'lucide-react'
import { GRADES, SIGNALS, readPacket, type Assessment, type Packet } from '@/lib/reviewPacket'
import { saveJson } from '@/lib/download'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { toCsv } from '@/lib/tsv'
import { saveText } from '@/lib/download'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Card, EmptyState, Notice, Stat } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Segmented } from '@/components/ui/overlay'

const KEY = 'masa.compare.current'
type Filter = 'all' | 'diff' | 'missing' | 'basis'
const FIELDS: { key: keyof Assessment; label: string; dict: Record<string, string> }[] = [
  { key: 'operational_signal', label: 'İşlem işareti', dict: SIGNALS },
  { key: 'legal_relevance', label: 'Mevzuat ilişkisi', dict: SIGNALS },
  { key: 'grounded_explanation', label: 'Otomatik gerekçe', dict: GRADES },
  { key: 'model_selection', label: 'Model seçimi', dict: GRADES },
]
const CLEAR = new Set(['supported', 'not_supported', 'correct', 'partially_correct', 'incorrect'])

function Slot({ label, p, onFile }: { label: string; p: { packet: Packet; verified: boolean; name: string } | null; onFile: (f: File) => void }) {
  return (
    <Card className="p-5">
      <p className="eyebrow">{label}</p>
      {p ? (
        <div className="mt-2">
          <p className="font-semibold text-ink">{p.packet.review.reviewer.name ?? 'Adsız değerlendirici'}</p>
          <p className="text-xs text-muted">{p.packet.review.reviewer.qualification ?? '—'} · {p.packet.review.reviewer.reviewed_on ? fmt.date(p.packet.review.reviewer.reviewed_on) : 'tarih yok'}</p>
          <p className="mt-1 truncate text-[0.6875rem] text-muted">{p.name}{!p.verified && ' · bütünlük doğrulanmadı'}</p>
        </div>
      ) : (
        <p className="mt-2 text-sm text-muted">Görüş dosyası seçilmedi.</p>
      )}
      <label className="mt-4 inline-flex">
        <input type="file" accept=".json" className="sr-only" onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])} />
        <span className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-md border border-line-strong bg-surface px-3 text-sm font-semibold hover:bg-surface-2"><FileUp className="size-4" /> {p ? 'Değiştir' : 'Dosya seç'}</span>
      </label>
    </Card>
  )
}

export default function ComparisonPage() {
  const [a, setA] = useState<{ packet: Packet; verified: boolean; name: string } | null>(null)
  const [b, setB] = useState<{ packet: Packet; verified: boolean; name: string } | null>(null)
  const [filter, setFilter] = useState<Filter>('all')

  useEffect(() => {
    idbGet(KEY).then((v: any) => { if (v) { setA(v.a); setB(v.b) } }).catch(() => {})
  }, [])
  useEffect(() => { if (a || b) idbSet(KEY, { a, b }).catch(() => {}) }, [a, b])

  const load = (set: typeof setA) => async (f: File) => {
    try {
      const r = await readPacket(f)
      set({ ...r, name: f.name })
    } catch (e) {
      toast.error('Dosya açılamadı', { description: (e as Error).message })
    }
  }

  const sameCase = a && b && a.packet.evidence.case_reference.analysis_sha256 === b.packet.evidence.case_reference.analysis_sha256
  const rows = useMemo(() => {
    if (!a || !b) return []
    const titles = new Map((a.packet.analysis?.targets ?? b.packet.analysis?.targets ?? []).map((t) => [t.id, t.title]))
    const map = (p: Packet) => new Map<string, Assessment>([['case', p.review.case_assessment], ...p.review.findings.map((f) => [f.target_id!, f] as [string, Assessment])])
    const ma = map(a.packet)
    const mb = map(b.packet)
    const ids = [...new Set([...ma.keys(), ...mb.keys()])]
    return ids.map((id) => {
      const x = ma.get(id)
      const y = mb.get(id)
      const diff = FIELDS.some((f) => (x?.[f.key] ?? null) !== (y?.[f.key] ?? null))
      const missing = FIELDS.slice(0, 2).some((f) => !x?.[f.key] || !y?.[f.key] || x?.[f.key] === 'uncertain' || y?.[f.key] === 'uncertain')
      const basis = JSON.stringify([...(x?.source_ids ?? [])].sort()) !== JSON.stringify([...(y?.source_ids ?? [])].sort())
      return { id, title: id === 'case' ? 'İncelemenin bütünü' : (titles.get(id) ?? id), x, y, diff, missing, basis }
    })
  }, [a, b])
  const shown = rows.filter((r) => filter === 'all' || (filter === 'diff' && r.diff) || (filter === 'missing' && r.missing) || (filter === 'basis' && r.basis))
  const agreement = useMemo(() => {
    let n = 0
    let same = 0
    for (const r of rows)
      for (const f of FIELDS) {
        const x = r.x?.[f.key] as string | null
        const y = r.y?.[f.key] as string | null
        if (x && y && CLEAR.has(x) && CLEAR.has(y)) {
          n++
          if (x === y) same++
        }
      }
    return { n, same, pct: n ? Math.round((same / n) * 100) : null }
  }, [rows])

  const download = () => {
    saveJson(
      {
        format: 'procurement_review_comparison_v1',
        generated_at: new Date().toISOString(),
        case_reference: a?.packet.evidence.case_reference,
        reviewers: [a?.packet.review.reviewer, b?.packet.review.reviewer],
        agreement,
        rows: rows.map((r) => ({ target_id: r.id, title: r.title, a: r.x, b: r.y, differs: r.diff, missing_or_uncertain: r.missing, basis_differs: r.basis })),
      },
      `gorus-karsilastirma-${fmt.today()}.json`,
    )
  }
  const csv = () =>
    saveText(
      toCsv([
        ['Bölüm', ...FIELDS.flatMap((f) => [`${f.label} · A`, `${f.label} · B`]), 'Farklı'],
        ...rows.map((r) => [r.title, ...FIELDS.flatMap((f) => [f.dict[(r.x?.[f.key] as string) ?? ''] ?? '—', f.dict[(r.y?.[f.key] as string) ?? ''] ?? '—']), r.diff ? 'Evet' : 'Hayır']),
      ]),
      `gorus-karsilastirma-${fmt.today()}.csv`,
      'text/csv;charset=utf-8',
    )

  return (
    <Page wide>
      <PageHeader
        eyebrow={<><GitCompare className="size-3.5 text-brass" /> İnsan değerlendirmesi</>}
        title="İki görüşü karşılaştır"
        lead="İki değerlendiricinin aynı inceleme için verdiği görüşleri yan yana görün. Yalnız iki açık puan uyuma sayılır; boş, belirsiz ve kapsam dışı yanıtlar ayrı izlenir."
        actions={rows.length > 0 && (
          <>
            <Button icon={<FileSpreadsheet />} onClick={csv}>CSV</Button>
            <Button variant="primary" icon={<Download />} onClick={download}>Karşılaştırmayı indir</Button>
          </>
        )}
      />
      <div className="grid gap-4 md:grid-cols-2">
        <Slot label="Görüş A" p={a} onFile={load(setA)} />
        <Slot label="Görüş B" p={b} onFile={load(setB)} />
      </div>
      {a && b && !sameCase && (
        <Notice tone="warning" title="Dosyalar aynı incelemeye ait değil" className="mt-4">
          <ShieldAlert className="hidden" />Analiz kimlikleri farklı. Karşılaştırma yalnız bölüm kimliği eşleşen alanlar için anlamlıdır.
        </Notice>
      )}
      {!rows.length ? (
        <Card className="mt-6">
          <EmptyState icon={<GitCompare />} title="İki görüş dosyası seçin" description="Seçimleriniz bu tarayıcıda hatırlanır; sayfadan ayrılsanız da yeniden seçmeniz gerekmez." />
        </Card>
      ) : (
        <>
          <Card className="mt-6 grid grid-cols-2 gap-6 p-5 sm:grid-cols-4">
            <Stat label="Bölüm" value={rows.length} />
            <Stat label="Farklı puan" value={rows.filter((r) => r.diff).length} tone="warning" />
            <Stat label="Dayanak seçimi farklı" value={rows.filter((r) => r.basis).length} tone="info" />
            <Stat label="Açık puanlarda uyum" value={agreement.pct === null ? '—' : `%${agreement.pct}`} hint={`${agreement.same} / ${agreement.n} puan`} tone="good" />
          </Card>
          <div className="mb-3 mt-6 flex justify-between">
            <Segmented
              label="Karşılaştırma filtresi"
              value={filter}
              onChange={setFilter}
              options={[
                { value: 'all', label: 'Tüm bulgular', count: rows.length },
                { value: 'diff', label: 'Farklı puanlar', count: rows.filter((r) => r.diff).length },
                { value: 'missing', label: 'Eksik veya belirsiz', count: rows.filter((r) => r.missing).length },
                { value: 'basis', label: 'Dayanak seçimi farklı', count: rows.filter((r) => r.basis).length },
              ]}
            />
          </div>
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-surface-2/60 text-left text-[0.6875rem] uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-4 py-2.5">Bölüm</th>
                  {FIELDS.map((f) => <th key={f.key} className="px-4 py-2.5">{f.label}</th>)}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {shown.map((r) => (
                  <tr key={r.id} className={cn('align-top', r.diff && 'bg-warning-soft/30')}>
                    <td className="max-w-xs px-4 py-3">
                      <p className="font-semibold text-ink">{r.title}</p>
                      <p className="font-mono text-[0.6875rem] text-muted">{r.id}</p>
                    </td>
                    {FIELDS.map((f) => {
                      const x = r.x?.[f.key] as string | null
                      const y = r.y?.[f.key] as string | null
                      const d = (x ?? null) !== (y ?? null)
                      return (
                        <td key={f.key} className="px-4 py-3">
                          <p className={cn('text-xs', d ? 'font-semibold text-ink' : 'text-ink-2')}><span className="mr-1 font-mono text-muted">A</span>{x ? f.dict[x] ?? x : '—'}</p>
                          <p className={cn('mt-1 text-xs', d ? 'font-semibold text-serious' : 'text-ink-2')}><span className="mr-1 font-mono text-muted">B</span>{y ? f.dict[y] ?? y : '—'}</p>
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </Page>
  )
}
