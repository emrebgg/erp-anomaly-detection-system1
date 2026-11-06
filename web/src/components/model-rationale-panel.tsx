import { useEffect, useId, useRef, useState } from 'react'
import { Download, LoaderCircle, Sparkles } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { jsonRequest, localRequest } from '@/lib/local-workspace'
import { DRAFT_SECTIONS, DRAFT_VERSION, boundDraftText, draftAttemptKey, draftTargets, isDraftUpdate, isModelRationales, latestDrafts, verifyDraftDigests } from '@/lib/model-rationales'
import type { ReviewResult } from '@/lib/procurement-legal'

export function ModelRationalePanel({ result, onUpdated }: { result: ReviewResult; onUpdated?: (next: ReviewResult) => void }) {
  const raw = result.model_rationales
  const bundle = raw && isModelRationales(raw, result) ? raw : undefined
  const targets = draftTargets(result, bundle?.version)
  const last = bundle?.attempts.at(-1)
  const [selected, setSelected] = useState(last ? draftAttemptKey(last) : targets[0]?.key ?? '')
  const [busy, setBusy] = useState(false), [error, setError] = useState('')
  const [memorySaver, setMemorySaver] = useState(last?.request.keep_alive === 0)
  const pending = useRef<AbortController | null>(null), id = useId()
  useEffect(() => () => pending.current?.abort(), [])
  if (!targets.length && !raw) return null
  const target = targets.find(t => t.key === selected) ?? targets[0]
  const attempts = bundle ? latestDrafts(bundle) : []
  async function generate() {
    if (busy || !onUpdated || !result.review_session_id || !target?.argument_id) return
    pending.current?.abort(); const controller = new AbortController(); pending.current = controller
    setBusy(true); setError('')
    try {
      const next = await localRequest<unknown>('/api/operator/model-rationales', { ...jsonRequest('POST', {
        session_id: result.review_session_id, expected_analysis_sha256: result.analysis_sha256,
        expected_model_rationales_sha256: bundle?.bundle_sha256, section: target.section, finding_id: target.finding_id, argument_id: target.argument_id,
        execution_profile: memorySaver ? 'memory_saver' : 'standard',
      }), signal: controller.signal })
      if (controller.signal.aborted) return
      if (!isDraftUpdate(next, result, target.section, target.finding_id, target.argument_id) || !await verifyDraftDigests(next.model_rationales, next)) throw Error('Gerekçe, görüntülenen olgular ve kaynaklarla eşleşmedi. Önceki inceleme korunuyor.')
      if (!controller.signal.aborted) onUpdated(next)
    } catch (e) { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : 'Model gerekçesi hazırlanamadı.') }
    finally { if (!controller.signal.aborted) setBusy(false) }
  }
  function download() {
    if (!bundle) return
    const url = URL.createObjectURL(new Blob([JSON.stringify({ format: 'procurement_model_draft_receipt_v1', model_rationales: bundle }, null, 2)], { type: 'application/json' }))
    const a = document.createElement('a'); a.href = url; a.download = 'model-gerekcesi-uretim-kaydi.json'; a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return <section className="space-y-4 rounded-xl border bg-card p-5 sm:p-6" aria-label="LLM ile bulguya özel gerekçe" data-testid="model-rationale-panel">
    <div className="space-y-2"><h2 className="flex items-center gap-2 text-base font-semibold"><Sparkles className="size-4" aria-hidden />LLM ile bulguya özel gerekçe</h2><p className="max-w-3xl text-sm leading-7 text-muted-foreground">Yerel model, hesaplanan olguları seçili tek mevzuat dayanağıyla açıklayan bir taslak yazar. Her dayanağın koşulları kendi metniyle birlikte gösterilir. Taslak, asıl belgeler ve hukuk değerlendirmesiyle incelenmelidir.</p></div>
    {onUpdated && result.review_session_id && target && <div className="space-y-3"><label className="block space-y-2 text-sm" htmlFor={id}><span>Gerekçelendirilecek bulgu ve mevzuat dayanağı</span><select id={id} className="w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm" value={target.key} disabled={busy} onChange={e => setSelected(e.target.value)}>{targets.map(t => <option key={t.key} value={t.key}>{t.label}</option>)}</select></label><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={memorySaver} disabled={busy} onChange={e => setMemorySaver(e.target.checked)} />Düşük bellekle çalıştır</label><p className="text-xs leading-6 text-muted-foreground">{memorySaver ? "Diğer uygulamalar açıkken bellek kullanımını azaltır; birkaç dakika sürebilir." : "Standart çalışma, model için daha fazla boş ekran kartı belleği gerektirir."}</p><Button size="sm" variant="outline" onClick={generate} disabled={busy || (bundle?.attempts.length ?? 0) >= 64}>{busy ? <LoaderCircle className="animate-spin" aria-hidden /> : <Sparkles aria-hidden />}{busy ? 'Model gerekçeyi yazıyor…' : 'Kaynaklı gerekçe taslağı yaz'}</Button><p className="text-xs leading-6 text-muted-foreground">Yeni taslağın kayıtta ve raporda bulunması için incelemeyi kaydedin. Önceki kaydedilmiş dosya kendi sonucuyla korunur.</p></div>}
    {raw && !bundle && <p role="alert" className="text-sm text-destructive">Model gerekçesinin kaynak bağlantıları doğrulanamadı.</p>}
    {bundle && bundle.version !== DRAFT_VERSION && <p className="rounded-lg border p-3 text-xs leading-6 text-muted-foreground">Önceki sürümün model taslağı özgün hâliyle gösteriliyor. Güncel model ve metin denetimlerini kullanmak için kayıtlardan yeni inceleme hazırlayın; hukuki koşulları asıl belgelerle yeniden karşılaştırın.</p>}
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    {last?.mode === 'fallback' && <p role="status" className="rounded-lg border p-3 text-xs leading-6 text-muted-foreground">Son model denemesi kabul edilmedi. Varsa önceki kabul edilmiş taslak ve mevcut kaynaklı değerlendirme korunuyor.</p>}
    {busy && <p role="status" className="text-xs text-muted-foreground">Mevcut bulgular ve kaynaklı değerlendirme gösterilmeye devam ediyor.</p>}
    {attempts.map(attempt => {
      const context = targets.find(t => t.key === draftAttemptKey(attempt))?.packet
      const argument = attempt.argument_id ? context?.arguments[0] : undefined
      return <article key={draftAttemptKey(attempt)} className="space-y-4 rounded-lg border bg-muted/10 p-4" data-testid="model-rationale-draft"><div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-semibold">{DRAFT_SECTIONS[attempt.section]} · {attempt.finding_id}</h3><Badge variant="outline">{attempt.mode === 'llm_draft' ? 'Modelin yazdığı taslak' : 'Model taslağı kabul edilmedi'}</Badge></div>
        {argument && <div className="space-y-2 rounded-lg border bg-background p-3 text-sm leading-7" data-testid="model-rationale-conditions"><h4 className="font-semibold">{argument.law} · {argument.article}</h4><p className="text-xs font-medium text-muted-foreground">Bu dayanağın koşulları · uygulamanın kaynaklı açıklaması</p><p>{argument.conditional_application}</p></div>}
        {attempt.body ? <><p className="text-xs leading-6 text-muted-foreground">Kaynak ve olgu bağlantıları denetlendi; metnin anlamı ve hukuki yeterliliği bağımsız doğrulanmadı. Kesin hukuki sonuç değildir. Metindeki dayanak adı ve madde numarası doğrulanmış uygulama kaydından gelir.</p><dl className="space-y-4 text-sm leading-7">{([['case_summary','Olgunun açıklaması'],['rule_application','Hükmün olguya uygulanması'],['uncertainty','Eksikler ve alternatif açıklama']] as const).map(([field, label]) => <div key={field}><dt className="font-semibold">{label}</dt><dd className="mt-1 whitespace-pre-line break-words">{context ? boundDraftText(attempt.body![field], context) : attempt.body![field]}</dd></div>)}</dl>
          <details className="border-t pt-3"><summary className="cursor-pointer text-sm font-medium">Modele verilen olgular ve resmî metin</summary><div className="mt-4 space-y-4"><dl className="space-y-3 text-sm">{context?.facts.filter(f => attempt.body!.fact_ids.includes(f.id)).map(f => <div key={f.id}><dt className="font-medium">{f.label}</dt><dd className="mt-1 break-words text-muted-foreground">{f.value} · {f.id}</dd></div>)}</dl>{context?.arguments.filter(a => attempt.body!.argument_ids.includes(a.id)).map(a => <div key={a.id} className="space-y-2 rounded-lg border p-3"><h4 className="text-sm font-semibold">{a.law} · {a.article}</h4>{a.official_texts.map(e => <blockquote key={e.id} className="border-l-2 pl-3 text-xs leading-6 text-muted-foreground">{e.text}<span className="mt-1 block">{e.id}</span></blockquote>)}</div>)}</div></details></> : <p className="text-sm leading-7 text-muted-foreground">Gerekçe üretimi tamamlanamadı veya yanıt denetimleri geçmedi. Mevcut hesaplanan bulgu ve kaynaklı değerlendirme korunur; daha sonra yeniden deneyebilirsiniz.</p>}
        <p className="break-all text-xs leading-6 text-muted-foreground">{new Date(attempt.generated_at).toLocaleString('tr-TR', { timeZone: 'Europe/Istanbul' })} · {attempt.request.model}<br />Kanıt paketi: {attempt.packet_sha256}</p>
      </article>
    })}
    {bundle && <Button size="sm" variant="ghost" onClick={download}><Download aria-hidden />İstek, yanıt ve atıf kaydını indir</Button>}
    {!onUpdated && !bundle && <p className="text-xs text-muted-foreground">Yeni model taslağı için kayıtları yeniden inceleyin.</p>}
  </section>
}
