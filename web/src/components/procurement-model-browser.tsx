import { ArrowRight, Search } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { Loadable, Pagination } from '@/components/primitives'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useApi } from '@/hooks/use-api'
import { isModelPage, MODEL_NAMES, SOURCE_NAMES, type ModelFilters, type ModelPage, type ModelSource, type ModelView } from '@/lib/procurement-workspace'

const selectClass = 'w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm'
const VIEWS = { all: 'Tüm kayıtlar', alarms: 'Alarm verenler', without_alarm: 'Alarm vermeyenler' }

export function ProcurementModelBrowser() {
  const [params, setParams] = useSearchParams()
  const source: ModelSource = params.get('source') === 'finrca' ? 'finrca' : 'synb2b'
  const view: ModelView = Object.hasOwn(VIEWS, params.get('view') ?? '') ? params.get('view') as ModelView : 'alarms'
  const family = Object.hasOwn(MODEL_NAMES, params.get('family') ?? '') ? params.get('family')! : 'all'
  const rawPage = Number(params.get('page') ?? '1')
  const page = Number.isSafeInteger(rawPage) && rawPage > 0 && rawPage <= 1_000_000 ? rawPage : 1
  const rawLimit = Number(params.get('limit') ?? '20'), limit = [10, 20, 50].includes(rawLimit) ? rawLimit : 20
  const query = (params.get('q') ?? '').trim().slice(0, 120), cohort = (params.get('cohort') ?? '').slice(0, 40)
  const filters: ModelFilters = { source, view, family, query, cohort, page, limit }
  const encoded = new URLSearchParams(Object.fromEntries(Object.entries(filters).map(([k, v]) => [k, String(v)])))
  const state = useApi<ModelPage>(`/api/procurement-legal/model-cases?${encoded}`)
  const valid = state.data && isModelPage(state.data, filters)
  const checked = { ...state, data: valid && !state.error ? state.data : undefined, error: state.error ?? (state.data && !valid ? new Error('Kayıt listesi seçilen kaynak ve filtrelerle eşleşmedi. Listeyi yenileyin.') : undefined) }
  function update(patch: Record<string, string>, keepPage = false) {
    const next = new URLSearchParams(params)
    if (!keepPage) next.delete('page')
    for (const [key, value] of Object.entries(patch)) { if (value) next.set(key, value); else next.delete(key) }
    setParams(next)
  }
  return <section id="model-kayitlari" aria-label="Model kayıtları" className="scroll-mt-20 rounded-xl border bg-card p-5 sm:p-6" data-testid="model-browser">
    <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="text-lg font-semibold">Model kayıtları</h2><p className="mt-2 text-xs leading-relaxed text-muted-foreground">Tüm kilitli V3 test kayıtlarında gezinin. Model tahminleri gösterilir; yayıncı cevap etiketleri bu listeye ve inceleme taslağına verilmez.</p></div><div className="flex flex-wrap gap-2"><Button size="sm" variant="ghost" onClick={() => setParams({ source, view: 'all' })}>Filtreleri sıfırla</Button><Button size="sm" variant="outline" asChild><Link to="/fatura-odeme">Model sonuçları<ArrowRight /></Link></Button></div></div>
    <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <label className="space-y-1 text-xs font-medium">Veri kaynağı<select aria-label="Model veri kaynağı" className={selectClass} value={source} onChange={e => update({ source: e.target.value, cohort: '' })}>{Object.entries(SOURCE_NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label className="space-y-1 text-xs font-medium">Görünüm<select aria-label="Model kayıt görünümü" className={selectClass} value={view} onChange={e => update({ view: e.target.value })}>{Object.entries(VIEWS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label className="space-y-1 text-xs font-medium">Modelin önerdiği sınıf<select aria-label="Model sınıfı" className={selectClass} value={family} onChange={e => update({ family: e.target.value === 'all' ? '' : e.target.value })}><option value="all">Tüm sınıflar</option>{Object.entries(MODEL_NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label className="space-y-1 text-xs font-medium">Sayfa boyutu<select aria-label="Sayfadaki kayıt sayısı" className={selectClass} value={limit} onChange={e => update({ limit: e.target.value })}>{[10, 20, 50].map(n => <option key={n} value={n}>{n} kayıt</option>)}</select></label>
    </div>
    <form key={`${source}:${query}`} className="mt-4 flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); update({ q: String(new FormData(e.currentTarget).get('q') ?? '').trim() }) }}><label className="min-w-0 flex-1 space-y-1 text-xs font-medium">Kayıt kimliğinde ara<Input aria-label="Kayıt kimliğinde ara" name="q" maxLength={120} defaultValue={query} placeholder="Kayıt no veya bir bölümü" /></label><Button type="submit" variant="outline"><Search />Ara</Button>{query && <Button variant="ghost" type="button" onClick={() => update({ q: '' })}>Aramayı temizle</Button>}</form>
    <p className="my-4 text-xs leading-relaxed text-muted-foreground">Skor, doğrulanmış hile olasılığı değildir. SynB2B fatura işlemleri; FinRCA birincil kaydı verilen finans vakalarıdır. Sentetik kayıtlar için ülke ve mevzuat kapsamı tahmin edilmez.</p>
    <Loadable state={checked} rows={5}>{data => <div data-testid="model-browser-results">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3"><p className="text-sm tabular-nums">{SOURCE_NAMES[source]}: <strong>{data.source_records.toLocaleString('tr-TR')}</strong> test kaydı · filtrede <strong>{data.total.toLocaleString('tr-TR')}</strong> kayıt</p><label className="flex min-w-0 items-center gap-2 text-xs">Test grubu<select aria-label="Model test grubu" className={selectClass} value={cohort} onChange={e => update({ cohort: e.target.value })}><option value="">Tüm gruplar</option>{data.cohorts.map((c, i) => <option key={c} value={c}>Grup {i+1} · {c.split('_').pop()}</option>)}</select></label></div>
      <div className="divide-y">{data.rows.map(row => <div key={`${row.cohort}:${row.case_id}`} data-testid="model-browser-row" className="flex flex-wrap items-center justify-between gap-3 py-4"><div className="min-w-0"><p className="text-sm font-medium">{MODEL_NAMES[row.predicted_class]}<span className="ml-2 text-xs font-normal text-muted-foreground">{row.alarm ? 'Alarm' : 'Hedef alarm yok'}</span></p><p className="mt-1 break-all text-xs text-muted-foreground">{row.case_id}</p><p className="mt-1 text-xs text-muted-foreground">{row.cohort} · skor {row.score.toLocaleString('tr-TR', { maximumFractionDigits: 4 })}</p></div><Button size="sm" variant="outline" asChild><Link to={`/satin-alma-inceleme?cohort=${encodeURIComponent(row.cohort)}&identity=${encodeURIComponent(row.case_id)}`}>İncelemeye aktar<ArrowRight /></Link></Button></div>)}{data.total === 0 && <p className="rounded-lg border border-dashed p-5 text-sm text-muted-foreground">Bu filtreyle kayıt bulunamadı. Aramayı veya model sınıfını değiştirin.</p>}</div>
      <Pagination page={page} pageSize={limit} total={data.total} onPage={next => update({ page: String(next) }, true)} />
      {data.pages > 1 && <form key={`${source}:${page}`} className="mt-3 flex flex-wrap items-center gap-2" onSubmit={e => { e.preventDefault(); const n = Number(new FormData(e.currentTarget).get('page')); if (Number.isInteger(n) && n >= 1 && n <= data.pages) update({ page: String(n) }, true) }}><label className="text-xs text-muted-foreground" htmlFor="model-page">Sayfaya git</label><Input id="model-page" name="page" className="w-24" type="number" min={1} max={data.pages} defaultValue={page} /><Button size="sm" variant="outline" type="submit">Git</Button></form>}
    </div>}</Loadable>
    {checked.error && page > 1 && <Button variant="outline" className="mt-3" onClick={() => update({ page: '' })}>İlk sayfaya dön</Button>}
  </section>
}
