import { useMemo, useState } from 'react'
import { PageHeader } from '@/components/layout/app-shell'
import { Loadable, Section, StatTile } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { useApi } from '@/hooks/use-api'
import { useApp } from '@/context/app-state'
import { formatInteger, formatPercent } from '@/lib/format'

type Domain = 'sales' | 'procurement'
type LabelValue = 'anomaly' | 'normal' | 'uncertain' | 'unassessable'
interface Binding { sample_id: string; source_analysis_id: string; detector_analysis_id: string; protocol_version: string; sample_sha256: string }
interface Sample extends Binding { domain: Domain; sample_id: string; total: number; strata: number; items: { entity_id: string }[] }
interface ReviewEvent { event_id: number; reviewer_id?: string; adjudicator_id?: string; label: LabelValue; note?: string; protocol_note?: string; valid?: boolean; created_at?: string }
interface History { annotations: ReviewEvent[]; adjudications: ReviewEvent[] }
interface Metrics {
  sample_entities: number; adjudicated_entities: number; label_coverage: { raw: number; weighted: number; unresolved_raw: number }
  identified_label_precision: number | null; identified_label_recall: number | null
  unresolved_bounds: { precision: [number | null, number | null]; recall: [number | null, number | null] }
  interval_95: { precision: [number, number] | null; recall: [number, number] | null } | null
  interval_reason?: string; scope: string
}

function bindingParams(binding: Binding) {
  return new URLSearchParams(binding as unknown as Record<string, string>).toString()
}

async function send<T>(url: string, method: 'PUT' | 'POST', body: unknown): Promise<T> {
  const response = await fetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(typeof payload.detail === 'string' ? payload.detail : `İstek başarısız (${response.status})`)
  return payload as T
}

function Evidence({ value }: { value: unknown }) {
  if (value === null || value === undefined || value === '') return <span className="text-muted-foreground">—</span>
  if (Array.isArray(value)) return <div className="space-y-2">{value.map((item, index) => <div className="rounded-md border p-2" key={index}><Evidence value={item} /></div>)}</div>
  if (typeof value === 'object') return <dl className="grid gap-x-4 sm:grid-cols-2">{Object.entries(value as Record<string, unknown>).map(([key, item]) => <div className="min-w-0 border-b py-2" key={key}><dt className="text-xs text-muted-foreground">{key.replaceAll('_', ' ')}</dt><dd className="break-words text-sm font-medium"><Evidence value={item} /></dd></div>)}</dl>
  return <span className="break-words">{String(value)}</span>
}

function pct(value: number | null | undefined) { return typeof value === 'number' ? formatPercent(value) : 'Ölçülemiyor' }

export function ExpertReviewPage() {
  const { reviewer } = useApp()
  const [domain, setDomain] = useState<Domain>('procurement')
  const sampleState = useApi<Sample>(`/api/expert-review/${domain}/sample`)
  const sample = sampleState.data
  const [entityId, setEntityId] = useState('')
  const [label, setLabel] = useState<LabelValue | ''>('')
  const [adjudicatedLabel, setAdjudicatedLabel] = useState<LabelValue | ''>('')
  const [note, setNote] = useState('')
  const [protocolNote, setProtocolNote] = useState('')
  const [actionError, setActionError] = useState('')
  const [refresh, setRefresh] = useState(0)
  const activeId = useMemo(() => sample?.items.some((item) => item.entity_id === entityId) ? entityId : '', [sample, entityId])
  const query = sample ? bindingParams(pickBinding(sample)) : ''
  const evidenceState = useApi<Record<string, unknown>>(activeId && sample ? `/api/expert-review/${domain}/sample/${encodeURIComponent(activeId)}/evidence?${query}` : null)
  const historyState = useApi<History>(activeId && sample ? `/api/expert-review/${domain}/sample/${encodeURIComponent(activeId)}/history?${query}&v=${refresh}` : null)
  const metricsState = useApi<Metrics>(sample ? `/api/expert-review/${domain}/sample/metrics?${query}&v=${refresh}` : null)

  async function annotate() {
    if (!sample || !activeId || !reviewer.trim() || !label) return
    setActionError('')
    try {
      await send(`/api/expert-review/${domain}/sample/${encodeURIComponent(activeId)}/annotations`, 'PUT', {
        expectedbinding: pickBinding(sample), reviewer_id: reviewer.trim(), label, note,
      })
      setRefresh((value) => value + 1)
    } catch (error) { setActionError(error instanceof Error ? error.message : 'Karar kaydedilemedi.') }
  }

  async function adjudicate() {
    if (!sample || !activeId || !reviewer.trim() || !adjudicatedLabel || !protocolNote.trim()) return
    setActionError('')
    try {
      await send(`/api/expert-review/${domain}/sample/${encodeURIComponent(activeId)}/adjudication`, 'POST', {
        expectedbinding: pickBinding(sample), adjudicator_id: reviewer.trim(), label: adjudicatedLabel, protocol_note: protocolNote,
      })
      setRefresh((value) => value + 1)
    } catch (error) { setActionError(error instanceof Error ? error.message : 'Uzlaşı kararı kaydedilemedi.') }
  }

  return <>
    <PageHeader title="Uzman doğrulaması" description="Dondurulmuş olasılık örneklemindeki kaynak kayıtları, model işaretini göstermeden bağımsız biçimde değerlendirin." />
    <Alert>
      <AlertTitle>Bu ekran etiket toplar; hile sonucu vermez</AlertTitle>
      <AlertDescription>Karar kapsamı süreç veya kayıt anomalisidir. Hile ve hukuki sonuç bu örneklerle doğrulanamaz. Uzman adları kullanıcı tarafından yazılır; uygulama kimlik veya rol doğrulaması yapmaz. Önce herkes bağımsız kararını kaydeder; uzlaşı kararı en az iki ayrı uzman kararına bağlanır.</AlertDescription>
    </Alert>
    <div className="grid gap-5 xl:grid-cols-[minmax(15rem,0.7fr)_minmax(0,1.5fr)]">
      <div className="flex flex-col gap-5">
        <Section title="Dondurulmuş örneklem" description="Liste yalnız kayıt kimliklerini gösterir; seçim grubu, model sinyali ve örnekleme ağırlığı gizlidir.">
          <div className="flex flex-col gap-3">
            <Label htmlFor="expert-domain">Kaynak</Label>
            <Select value={domain} onValueChange={(value) => { setDomain(value as Domain); setEntityId(''); setActionError('') }}>
              <SelectTrigger id="expert-domain" aria-label="Kaynak veri kümesi"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="procurement">BPI satın alma günlüğü</SelectItem><SelectItem value="sales">SALT satış siparişleri</SelectItem></SelectContent>
            </Select>
            <Loadable state={sampleState} rows={3}>
              {(data) => <>
                <p className="text-xs leading-relaxed text-muted-foreground">{formatInteger(data.total)} kayıt · {data.strata} örnekleme katmanı · kaynak <code>{data.source_analysis_id.slice(0, 12)}</code> · dedektör <code>{data.detector_analysis_id.slice(0, 12)}</code></p>
                <div className="max-h-[34rem] overflow-y-auto rounded-lg border">
                  <ul className="divide-y">{data.items.map((item) => <li key={item.entity_id}><button type="button" onClick={() => { setEntityId(item.entity_id); setActionError('') }} aria-current={activeId === item.entity_id ? 'true' : undefined} className={`w-full px-3 py-2 text-left text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${activeId === item.entity_id ? 'bg-muted font-medium' : 'hover:bg-muted/60'}`}>{item.entity_id}</button></li>)}</ul>
                </div>
              </>}
            </Loadable>
          </div>
        </Section>
        <Loadable state={metricsState} rows={2}>
          {(metrics) => <Section title="Ağırlıklı örneklem özeti" description="Yalnız geçerli uzlaşı kararları kullanılır; eksik ve yetersiz kanıtlı kayıtlar normal sayılmaz.">
            <div className="grid gap-3 sm:grid-cols-2">
              <StatTile label="Adjudike etiket kapsamı" value={pct(metrics.label_coverage.weighted)} hint={`${formatInteger(metrics.adjudicated_entities)} / ${formatInteger(metrics.sample_entities)} kayıt`} />
              <StatTile label="Tanımlı etiket precision" value={pct(metrics.identified_label_precision)} />
              <StatTile label="Tanımlı etiket recall" value={pct(metrics.identified_label_recall)} />
              <StatTile label="Çözümlenmemiş kayıt" value={formatInteger(metrics.label_coverage.unresolved_raw)} />
            </div>
            <div className="mt-4 rounded-md border p-3 text-sm">
              <p className="font-medium">Çözümlenmemiş sonuç aralığı</p>
              <p className="mt-1 text-muted-foreground">Precision: {pct(metrics.unresolved_bounds.precision[0])}–{pct(metrics.unresolved_bounds.precision[1])} · Recall: {pct(metrics.unresolved_bounds.recall[0])}–{pct(metrics.unresolved_bounds.recall[1])}</p>
              <p className="mt-2 text-xs text-muted-foreground">{metrics.interval_95 ? `Koşullu %95 aralıklar: precision ${pct(metrics.interval_95.precision?.[0])}–${pct(metrics.interval_95.precision?.[1])}, recall ${pct(metrics.interval_95.recall?.[0])}–${pct(metrics.interval_95.recall?.[1])}.` : metrics.interval_reason}</p>
              <p className="mt-2 text-xs text-muted-foreground">{metrics.scope}</p>
            </div>
          </Section>}
        </Loadable>
      </div>
      <div className="flex flex-col gap-5">
        <Section title={activeId ? `Kaynak kanıtı · ${activeId}` : 'Kaynak kanıtı'} description="İnceleme için özgün kaynaktan getirilen alanlar.">
          {!activeId ? <p className="text-sm text-muted-foreground">Kaydı açmak için örneklemden bir kimlik seçin.</p> : <Loadable state={evidenceState} rows={5}>{(packet) => <Evidence value={packet} />}</Loadable>}
        </Section>
        {activeId && <>
          <Section title="Bağımsız değerlendirme" description="Bir kaydı yalnız yeterli dayanak varsa anomali veya normal olarak işaretleyin.">
            <div className="flex flex-col gap-3">
              {!reviewer.trim() && <Alert><AlertTitle>Önce denetçi adını girin</AlertTitle><AlertDescription>Üst menüdeki Denetçi adı alanı kullanılır.</AlertDescription></Alert>}
              <Label htmlFor="expert-label">Kaynak değerlendirmesi</Label>
              <Select value={label} onValueChange={(value) => setLabel(value as LabelValue)}><SelectTrigger id="expert-label"><SelectValue placeholder="Karar seçin" /></SelectTrigger><SelectContent>
                <SelectItem value="anomaly">Anomali</SelectItem><SelectItem value="normal">Normal</SelectItem><SelectItem value="uncertain">Belirsiz</SelectItem><SelectItem value="unassessable">Kanıt yetersiz</SelectItem>
              </SelectContent></Select>
              <Label htmlFor="expert-note">Dayanak ve kaynak notu</Label>
              <Textarea id="expert-note" value={note} maxLength={4000} onChange={(event) => setNote(event.target.value)} placeholder="Kararınızı destekleyen kaynak belgesi ve gözlemi yazın." />
              <Button onClick={annotate} disabled={!reviewer.trim() || !label}>Bağımsız kararı kaydet</Button>
            </div>
          </Section>
          <Section title="Karar geçmişi" description="Yeni bir bağımsız karar, mevcut uzlaşı kararını geçersiz kılar.">
            <Loadable state={historyState} rows={2}>{(history) => <div className="space-y-4">
              <div><h3 className="mb-2 text-sm font-medium">Bağımsız kararlar</h3>{history.annotations.length ? <ul className="space-y-2">{history.annotations.map((item) => <li className="rounded-md border p-3 text-sm" key={item.event_id}><span className="font-medium">{item.reviewer_id}: {item.label}</span><p className="mt-1 text-muted-foreground">{item.note || 'Not yok'}</p></li>)}</ul> : <p className="text-sm text-muted-foreground">Henüz karar yok.</p>}</div>
              <div><h3 className="mb-2 text-sm font-medium">Uzlaşı kararları</h3>{history.adjudications.length ? <ul className="space-y-2">{history.adjudications.map((item) => <li className="rounded-md border p-3 text-sm" key={item.event_id}><span className="font-medium">{item.adjudicator_id}: {item.label} · {item.valid ? 'geçerli' : 'geçersiz'}</span><p className="mt-1 text-muted-foreground">{item.protocol_note}</p></li>)}</ul> : <p className="text-sm text-muted-foreground">İki farklı uzmanın kararı sonrası uzlaşı eklenebilir.</p>}</div>
            </div>}</Loadable>
          </Section>
          <Section title="Uzlaşı kararı" description="Ayrı bir uzman, en az iki kişinin güncel kararını protokole göre değerlendirir.">
            <div className="flex flex-col gap-3">
              <Label htmlFor="adjudicated-label">Uzlaşı etiketi</Label>
              <Select value={adjudicatedLabel} onValueChange={(value) => setAdjudicatedLabel(value as LabelValue)}><SelectTrigger id="adjudicated-label"><SelectValue placeholder="Uzlaşı etiketi seçin" /></SelectTrigger><SelectContent>
                <SelectItem value="anomaly">Anomali</SelectItem><SelectItem value="normal">Normal</SelectItem><SelectItem value="uncertain">Belirsiz</SelectItem><SelectItem value="unassessable">Kanıt yetersiz</SelectItem>
              </SelectContent></Select>
              <Label htmlFor="protocol-note">Protokol uygulaması</Label>
              <Input id="protocol-note" value={protocolNote} maxLength={4000} onChange={(event) => setProtocolNote(event.target.value)} placeholder="Örn. protokol v1, kaynak fatura ve sipariş karşılaştırıldı" />
              <Button variant="outline" onClick={adjudicate} disabled={!reviewer.trim() || !adjudicatedLabel || !protocolNote.trim()}>Uzlaşı kararını kaydet</Button>
            </div>
          </Section>
        </>}
        {actionError && <Alert variant="destructive"><AlertTitle>Karar kaydedilemedi</AlertTitle><AlertDescription>{actionError}</AlertDescription></Alert>}
      </div>
    </div>
  </>
}

function pickBinding(sample: Sample): Binding {
  return { sample_id: sample.sample_id, source_analysis_id: sample.source_analysis_id, detector_analysis_id: sample.detector_analysis_id,
    protocol_version: sample.protocol_version, sample_sha256: sample.sample_sha256 }
}
