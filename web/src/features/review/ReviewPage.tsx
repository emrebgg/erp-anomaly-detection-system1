import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { toast } from 'sonner'
import {
  Sparkles,
  Play,
  Save,
  FileSpreadsheet,
  FileText,
  Printer,
  FileDown,
  Pencil,
  RotateCw,
  Plus,
  ChevronDown,
  Undo2,
  Redo2,
  CircleAlert,
  Mail,
  History,
  Check,
  Clock,
  Database,
  Upload,
  Cpu,
  ArrowRight,
  MoreHorizontal,
} from 'lucide-react'
import type { AnalysisResult, Argument, ModuleKey, Row } from '@/lib/api/types'
import { endpoints, hashesOf } from '@/lib/api/endpoints'
import { ApiError, errorMessage, formatImportIssue, type ApiIssue } from '@/lib/api/client'
import { MODULES } from '@/lib/modules'
import { MODULE_ICON } from '@/lib/nav'
import { validateTables, type CellIssue } from '@/lib/validate'
import { checkViews, diffFindings, findingViews, limitationsOf, summary, type FindingView } from '@/lib/findings'
import { useWorkspace, readDraft, writeDraft, clearDraft, hasUnsaved, patchResult, type Draft, emptyModule } from '@/stores/workspace'
import { useActions } from '@/stores/actions'
import { usePrefs, actorName } from '@/stores/prefs'
import { useExamples, useModelStatus, invalidateCases } from '@/lib/queries'
import { announceCasesChanged } from '@/lib/sync'
import { useHotkeys, isTyping } from '@/lib/hotkeys'
import { downloadUrl } from '@/lib/download'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, Disclaimer, Notice, Stat, Textarea, Field } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Menu, MenuContent, MenuItem, MenuLabel, MenuSep, MenuTrigger, Switch, Tabs, TabsContent, TabsList, TabsTrigger, Dialog, Tip } from '@/components/ui/overlay'
import { RecordGrid } from '@/features/shared/RecordGrid'
import { ContextForm, ImportPanel, SaveDialog } from '@/features/shared/Inputs'
import { ChecksTable, FindingsWorkspace, type RationaleHandlers } from '@/features/shared/Findings'
import { ProcessPanel } from './ProcessPanel'
import { quickExport } from '@/features/export/engine'
import { Term } from '@/features/shared/Glossary'

const PAYMENT_EXAMPLES = [
  { kind: 'overallocated', label: 'Tutar farkı örneği' },
  { kind: 'balanced', label: 'Belgeli toplu ödeme örneği' },
  { kind: 'unresolved', label: 'Eksik bağlantı örneği' },
  { kind: 'wrong_payee', label: 'Farklı alıcı örneği' },
]

function mapServerIssues(issues: ApiIssue[], tables: string[]): CellIssue[] {
  const out: CellIssue[] = []
  for (const i of issues) {
    const parts = String(i.field ?? '').split('.')
    const ti = parts.findIndex((p) => tables.includes(p))
    if (ti >= 0 && /^\d+$/.test(parts[ti + 1] ?? '') && parts[ti + 2])
      out.push({ table: parts[ti], row: Number(parts[ti + 1]), key: parts[ti + 2], message: i.message })
  }
  return out
}

function Stepper({ steps }: { steps: { label: string; state: 'done' | 'current' | 'todo' }[] }) {
  return (
    <ol className="mt-8 grid grid-cols-2 gap-2 sm:grid-cols-4" aria-label="İnceleme adımları">
      {steps.map((s, i) => (
        <li
          key={s.label}
          aria-current={s.state === 'current' ? 'step' : undefined}
          className={cn(
            'flex items-center gap-3 rounded-lg border px-3 py-2.5 transition-colors',
            s.state === 'current' ? 'border-brass/50 bg-brass-soft/50' : s.state === 'done' ? 'border-line bg-surface' : 'border-dashed border-line',
          )}
        >
          <span
            className={cn(
              'tnum grid size-6 shrink-0 place-items-center rounded-full font-mono text-[0.6875rem] font-bold',
              s.state === 'done' ? 'bg-good text-white' : s.state === 'current' ? 'bg-brass text-brass-ink' : 'bg-surface-2 text-muted',
            )}
          >
            {s.state === 'done' ? <Check className="size-3.5" /> : i + 1}
          </span>
          <span className={cn('text-sm font-semibold', s.state === 'todo' ? 'text-muted' : 'text-ink')}>{s.label}</span>
        </li>
      ))}
    </ol>
  )
}

export default function ReviewPage({ module }: { module: ModuleKey }) {
  const cfg = MODULES[module]
  const Icon = MODULE_ICON[module]
  const nav = useNavigate()
  const [params, setParams] = useSearchParams()
  const st = useWorkspace((s) => s.modules[module])
  const { patch, setTables, setResult, undo, redo, reset } = useWorkspace()
  const examples = useExamples()
  const model = useModelStatus()
  const notifyOnFinish = usePrefs((s) => s.notifyOnFinish)
  const collapsed = usePrefs((s) => s.sidebarCollapsed)
  const touchRecent = usePrefs((s) => s.touchRecent)
  const isUser = usePrefs((s) => s.mode) === 'user'
  const setExportTarget = useActions((s) => s.setExportTarget)
  const setPageActions = useActions((s) => s.setPage)

  const [tab, setTab] = useState(cfg.tables[0].key)
  const [resultsTab, setResultsTab] = useState('findings')
  const effectiveResultsTab =
    isUser && resultsTab !== 'findings' && resultsTab !== 'checks' ? 'findings' : resultsTab
  const [running, setRunning] = useState<{ at: number; ctrl: AbortController } | null>(null)
  const [importBusy, setImportBusy] = useState(false)
  const [importIssues, setImportIssues] = useState<ApiIssue[]>([])
  const [importWarnings, setImportWarnings] = useState<string[]>([])
  const [serverIssues, setServerIssues] = useState<CellIssue[]>([])
  const [saveOpen, setSaveOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [draft, setDraft] = useState<Draft | null>(null)
  const [inputsOpen, setInputsOpen] = useState(!st.result)
  const [openFile, setOpenFile] = useState(0)
  const [confirmReplace, setConfirmReplace] = useState<null | (() => void)>(null)
  const [busyRationale, setBusyRationale] = useState<{ key: string; at: number; ctrl: AbortController } | null>(null)
  const [batchProgress, setBatchProgress] = useState<{ done: number; total: number; currentId: string } | null>(null)
  const [sel, setSel] = useState<{ table: string; id: string } | null>(null)
  const [now, setNow] = useState(Date.now())
  const resultsRef = useRef<HTMLDivElement>(null)
  const inputsRef = useRef<HTMLDivElement>(null)
  const reviewSequence = useRef(0)
  const activeReview = useRef<AbortController | null>(null)
  const activeRationale = useRef<AbortController | null>(null)
  const draftGeneration = useRef(0)
  const sourceSequence = useRef(0)

  const cancelReview = useCallback(() => {
    reviewSequence.current++
    activeReview.current?.abort()
    activeReview.current = null
    setRunning(null)
  }, [])

  useEffect(() => () => {
    sourceSequence.current++
    reviewSequence.current++
    activeReview.current?.abort()
    const rationale = activeRationale.current
    activeRationale.current = null
    rationale?.abort()
  }, [module])

  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30_000)
    return () => clearInterval(t)
  }, [])

  const guard = useCallback(
    (fn: () => void) => {
      const cur = useWorkspace.getState().modules[module]
      if (hasUnsaved(cur)) setConfirmReplace(() => fn)
      else fn()
    },
    [module],
  )

  const beginSourceLoad = useCallback(() => {
    const sequence = ++sourceSequence.current
    const before = useWorkspace.getState().modules[module]
    setImportBusy(false)
    return {
      active: () => sourceSequence.current === sequence,
      accept: () => {
        if (sourceSequence.current !== sequence) return false
        if (useWorkspace.getState().modules[module] !== before) {
          toast('Kayıtlar yükleme sırasında değişti', { description: 'Güncel girdiler korundu. Kaynağı açmak için yeniden seçin.' })
          return false
        }
        return true
      },
    }
  }, [module])

  const loadInput = useCallback(
    (input: any, source: NonNullable<typeof st.source>, extra: Partial<typeof st> = {}) => {
      sourceSequence.current++
      setImportBusy(false)
      cancelReview()
      activeRationale.current?.abort()
      draftGeneration.current++
      setDraft(null)
      const loaded = cfg.load(input)
      useWorkspace.getState().patch(module, {
        ...emptyModule(),
        ...loaded,
        provider: 'template',
        source,
        title: extra.title ?? source.label,
        ...extra,
      })
      setServerIssues([])
      setImportIssues([])
      setInputsOpen(true)
      setTab(cfg.tables.find((t) => (loaded.tables[t.key] ?? []).length)?.key ?? cfg.tables[0].key)
    },
    [cfg, module, cancelReview],
  )

  const loadExample = useCallback(
    async (id?: string) => {
      const request = beginSourceLoad()
      try {
        if (module === 'procurement') {
          const list = examples.data?.items ?? (await endpoints.examples()).items
          const ex = list.find((e) => e.id === id) ?? list.find((e) => e.id === 'line_signals') ?? list[1]
          if (!request.accept()) return false
          loadInput(ex.payload, { kind: ex.id === 'local-empty' ? 'blank' : 'example', label: ex.title })
          return true
        }
        const data = await endpoints.module.example(cfg.moduleId!, module === 'payment' && PAYMENT_EXAMPLES.some((p) => p.kind === id) ? id : undefined)
        const label = module === 'payment' ? (PAYMENT_EXAMPLES.find((p) => p.kind === id)?.label ?? 'Örnek') : `${cfg.short} örneği`
        if (!request.accept()) return false
        loadInput(data, { kind: 'example', label })
        return true
      } catch (e) {
        if (request.active()) toast.error('Örnek yüklenemedi', { description: errorMessage(e) })
        return false
      }
    },
    [module, examples.data, cfg, loadInput, beginSourceLoad],
  )

  const runReview = useCallback(
    async (opts: { skipValidation?: boolean } = {}) => {
      const cur = useWorkspace.getState().modules[module]
      const issues = validateTables(cfg.tables, cur.tables, cur.context.audit_date)
      if (issues.length && !opts.skipValidation) {
        setInputsOpen(true)
        const first = issues.find((i) => i.row >= 0) ?? issues[0]
        if (first) setTab(first.table)
        toast.error(`${issues.length} alan düzeltilmeli`, {
          description: 'Hatalı hücreler kırmızıyla işaretlendi.',
          action: { label: 'Yine de gönder', onClick: () => runReview({ skipValidation: true }) },
        })
        setTimeout(() => inputsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 60)
        return
      }
      const ctrl = new AbortController()
      activeReview.current?.abort()
      activeReview.current = ctrl
      const sequence = ++reviewSequence.current
      setRunning({ at: Date.now(), ctrl })
      setServerIssues([])
      try {
        const body = cfg.build(cur)
        const r = module === 'procurement' ? await endpoints.review(body as any, { signal: ctrl.signal }) : await endpoints.module.review(cfg.moduleId!, body, { signal: ctrl.signal })
        if (sequence !== reviewSequence.current) return
        if (JSON.stringify(cfg.build(useWorkspace.getState().modules[module])) !== JSON.stringify(body)) {
          toast('Kayıtlar inceleme sırasında değişti', { description: 'Güncel kayıtlarla incelemeyi yeniden başlatın.' })
          return
        }
        setResult(module, r)
        setInputsOpen(false)
        setResultsTab('findings')
        const n = findingViews(r, module).length
        toast.success('İnceleme tamamlandı', { description: n ? `${n} inceleme adayı · ayrıntılar aşağıda` : 'Seçili kontrollerde işaret oluşmadı.' })
        if (document.hidden && notifyOnFinish && 'Notification' in window && Notification.permission === 'granted')
          new Notification('İnceleme tamamlandı', { body: `${cfg.title} · ${n} bulgu` })
        setTimeout(() => resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 80)
      } catch (e) {
        if (sequence !== reviewSequence.current) return
        if (e instanceof ApiError && e.kind === 'aborted') return
        if (e instanceof ApiError && e.issues.length) {
          const mapped = mapServerIssues(e.issues, cfg.tables.map((t) => t.key))
          setServerIssues(mapped)
          if (mapped[0]) setTab(mapped[0].table)
          setInputsOpen(true)
        }
        toast.error('İnceleme çalışmadı', { description: errorMessage(e) })
      } finally {
        if (sequence === reviewSequence.current) { activeReview.current = null; setRunning(null) }
      }
    },
    [cfg, module, notifyOnFinish, setResult],
  )

  const onFile = useCallback(
    (f: File) =>
      guard(async () => {
        const request = beginSourceLoad()
        setImportBusy(true)
        setImportIssues([])
        setImportWarnings([])
        try {
          const prev = module === 'procurement' ? await endpoints.importPreview(f) : await endpoints.module.importPreview(cfg.moduleId!, f)
          if (!request.accept()) return
          loadInput(prev.input, { kind: 'file', label: f.name }, { title: f.name.replace(/\.(xlsx|json)$/i, '') })
          const source = useWorkspace.getState().modules[module].source
          setImportWarnings([...(prev.warnings ?? []), ...(prev.notices ?? [])].map(formatImportIssue))
          const total = prev.counts ? Object.values(prev.counts).reduce((a, b) => a + b, 0) : undefined
          toast.success('Dosya okundu', {
            description: `${f.name}${total !== undefined ? ` · ${total} kayıt` : ''}. Kontrol edip incelemeyi başlatın.`,
            action: { label: 'İncelemeyi başlat', onClick: () => {
              if (useWorkspace.getState().modules[module].source === source) void runReview()
            } },
          })
        } catch (e) {
          if (!request.active()) return
          if (e instanceof ApiError) setImportIssues(e.issues.length ? e.issues : [{ message: e.message }])
          toast.error('Dosya okunamadı', { description: errorMessage(e) })
        } finally {
          if (request.active()) setImportBusy(false)
        }
      }),
    [guard, module, cfg, loadInput, runReview, beginSourceLoad],
  )

  const reviewLoadedSource = () => {
    const loaded = useWorkspace.getState().modules[module]
    const sequence = sourceSequence.current
    setTimeout(() => {
      if (sourceSequence.current === sequence && useWorkspace.getState().modules[module] === loaded)
        void runReview({ skipValidation: true })
    }, 50)
  }

  useEffect(() => {
    const ex = params.get('example')
    const isNew = params.get('new')
    const up = params.get('upload')
    const saved = params.get('saved')
    if (!ex && !isNew && !up && !saved) return
    const p = new URLSearchParams(params)
    ;['example', 'new', 'upload', 'saved'].forEach((k) => p.delete(k))
    setParams(p, { replace: true })
    if (isNew) guard(() => {
      sourceSequence.current++
      setImportBusy(false)
      cancelReview()
      activeRationale.current?.abort()
      draftGeneration.current++
      setDraft(null)
      reset(module)
      clearDraft(module)
      setInputsOpen(true)
      toast('Yeni inceleme', { description: 'Dosya yükleyin, örnek seçin veya kayıtları tabloya girin.' })
    })
    if (ex) guard(() => void loadExample(ex).then((loaded) => { if (loaded) reviewLoadedSource() }))
    if (up) setTimeout(() => setOpenFile((n) => n + 1), 120)
    if (saved)
      guard(async () => {
        const request = beginSourceLoad()
        try {
          const inp = await endpoints.cases.input(saved)
          let src: unknown = inp.input
          if (module !== 'procurement') {
            src = inp[`${module}_input`]
            if (!src) {
              const full = await endpoints.cases.get(saved)
              src = (full.snapshot.result[cfg.reviewKey!] as { input?: unknown } | undefined)?.input
            }
            if (!src) throw new Error('Bu kayıtta bu inceleme alanının girdisi yok.')
          }
          if (!request.accept()) return
          loadInput(src, { kind: 'case', label: inp.title }, { title: `${inp.title} · yeniden inceleme` })
          if (module === 'procurement' && inp.process_input)
            patch(module, { process: { ...useWorkspace.getState().modules[module].process, ...inp.process_input, referenceName: inp.process_input.reference ? 'Kayıttaki geçmiş' : null } })
          reviewLoadedSource()
        } catch (e) {
          if (request.active()) toast.error('Kayıt yüklenemedi', { description: errorMessage(e) })
        }
      })
  }, [params])

  useEffect(() => {
    const cur = useWorkspace.getState().modules[module]
    if (cur.result || Object.values(cur.tables).some((t) => t.length)) return
    const generation = draftGeneration.current
    let live = true
    readDraft(module).then((d) => {
      const current = useWorkspace.getState().modules[module]
      if (live && generation === draftGeneration.current && !current.result && !Object.values(current.tables).some((t) => t.length)) setDraft(d)
    })
    return () => { live = false }
  }, [module])
  useEffect(() => {
    const t = setTimeout(() => {
      if (st.dirty || (!st.result && Object.values(st.tables).some((x) => x.length))) writeDraft(module, st)
    }, 800)
    return () => clearTimeout(t)
  }, [st, module])

  const issues = useMemo(() => [...validateTables(cfg.tables, st.tables, st.context.audit_date), ...serverIssues], [cfg.tables, st.tables, st.context.audit_date, serverIssues])
  const issuesByTable = useMemo(() => {
    const m: Record<string, CellIssue[]> = {}
    for (const i of issues) (m[i.table] ??= []).push(i)
    return m
  }, [issues])
  const refIds = useMemo(() => {
    const m: Record<string, string[]> = {}
    for (const t of cfg.tables) m[t.key] = (st.tables[t.key] ?? []).map((r) => String(r.id ?? '')).filter(Boolean)
    return m
  }, [cfg.tables, st.tables])
  const views = useMemo(() => findingViews(st.result, module), [st.result, module])
  const prevViews = useMemo(() => findingViews(st.previous, module), [st.previous, module])
  const checks = useMemo(() => checkViews(st.result, module), [st.result, module])
  const sum = useMemo(() => summary(views, checks), [views, checks])
  const diff = useMemo(() => (st.previous ? diffFindings(prevViews, views) : null), [st.previous, prevViews, views])
  const limitations = useMemo(() => limitationsOf(st.result, module), [st.result, module])
  const totalRows = Object.values(st.tables).reduce((n, t) => n + t.length, 0)

  const changed = useMemo(() => {
    const m: Record<string, Set<string>> = {}
    if (!st.result || !st.reviewedTables || !st.dirty) return m
    for (const t of cfg.tables) {
      const set = new Set<string>()
      const a = st.tables[t.key] ?? []
      const b = st.reviewedTables[t.key] ?? []
      a.forEach((r, i) => {
        for (const c of t.cols) if (String(r[c.key] ?? '') !== String(b[i]?.[c.key] ?? '')) set.add(`${i}:${c.key}`)
      })
      m[t.key] = set
    }
    return m
  }, [st.result, st.reviewedTables, st.dirty, st.tables, cfg.tables])

  const highlight = useMemo(() => {
    const m: Record<string, Set<string>> = {}
    if (!sel) return m
    for (const t of cfg.tables) {
      const set = new Set<string>()
      for (const r of st.tables[t.key] ?? []) {
        if (t.key === sel.table) continue
        if (t.cols.some((c) => c.refTable === sel.table && String(r[c.key] ?? '') === sel.id)) set.add(String(r.id ?? ''))
      }
      m[t.key] = set
    }
    const selDef = cfg.tables.find((t) => t.key === sel.table)
    const selRow = (st.tables[sel.table] ?? []).find((r) => String(r.id) === sel.id)
    if (selDef && selRow)
      for (const c of selDef.cols) if (c.refTable && selRow[c.key]) (m[c.refTable] ??= new Set()).add(String(selRow[c.key]))
    return m
  }, [sel, cfg.tables, st.tables])

  const sessionAge = st.resultAt ? now - st.resultAt : 0
  const sessionWarn = !!st.result && sessionAge > 50 * 60_000
  const modelOk = model.data?.state === 'available'

  const save = async (title: string, actor: string) => {
    if (!st.result) return
    setSaving(true)
    try {
      const r = await endpoints.cases.save({
        session_id: st.result.review_session_id,
        expected_analysis_sha256: st.result.analysis_sha256,
        title,
        actor,
        ...hashesOf(st.result),
      })
      if (useWorkspace.getState().modules[module].result !== st.result) {
        invalidateCases()
        announceCasesChanged(r.case.id)
        toast.success('Önceki inceleme kaydedildi.', { action: { label: 'Kaydı aç', onClick: () => nav(`/dosyalar/${r.case.id}`) } })
        return
      }
      patch(module, { savedCaseId: r.case.id, savedAt: Date.now(), title })
      clearDraft(module)
      touchRecent({ id: r.case.id, title })
      invalidateCases()
      announceCasesChanged(r.case.id)
      setSaveOpen(false)
      toast.success(r.created ? 'İnceleme bu bilgisayara kaydedildi.' : 'Bu inceleme zaten kayıtlı.', {
        description: title,
        action: { label: 'Kaydı aç', onClick: () => nav(`/dosyalar/${r.case.id}`) },
      })
    } catch (e) {
      if (e instanceof ApiError && e.kind === 'expired')
        toast.error('İnceleme oturumunun süresi doldu', {
          description: 'Kaydetmek için incelemeyi yeniden çalıştırın; girdileriniz duruyor.',
          action: { label: 'Yeniden incele', onClick: () => runReview({ skipValidation: true }) },
        })
      else toast.error('Kaydedilemedi', { description: errorMessage(e) })
    } finally {
      setSaving(false)
    }
  }
  const openSave = () => {
    if (!st.result) return toast('Önce incelemeyi çalıştırın.')
    if (st.savedCaseId) return toast('Bu inceleme kayıtlı', { action: { label: 'Kaydı aç', onClick: () => nav(`/dosyalar/${st.savedCaseId}`) } })
    setSaveOpen(true)
  }

  const callRationale = async (key: string, fn: (signal: AbortSignal) => Promise<AnalysisResult>, label: string) => {
    const ctrl = new AbortController()
    activeRationale.current?.abort()
    activeRationale.current = ctrl
    setBusyRationale({ key, at: Date.now(), ctrl })
    const prevTitle = document.title
    document.title = `⏳ ${label} · Cerno`
    try {
      const r = await fn(ctrl.signal)
      if (activeRationale.current !== ctrl || useWorkspace.getState().modules[module].result !== st.result) return
      patchResult(module, r)
      if (document.hidden && notifyOnFinish && 'Notification' in window && Notification.permission === 'granted') new Notification(label, { body: 'Taslak hazır.' })
    } catch (e) {
      if (activeRationale.current !== ctrl || useWorkspace.getState().modules[module].result !== st.result) return
      if (e instanceof ApiError && e.kind === 'aborted') toast('İşlem bu ekranda iptal edildi')
      else if (e instanceof ApiError && e.kind === 'busy') toast.error('Model meşgul', { description: 'Başka bir istek işleniyor. Birkaç saniye sonra yeniden deneyin.' })
      else if (e instanceof ApiError && e.kind === 'too_large') toast.error('Bu inceleme için model bütçesi doldu', { description: 'Kalan bulgular kaynaklı gerekçeyle gösterilir.' })
      else toast.error('Açıklama yazılamadı', { description: errorMessage(e) })
    } finally {
      if (activeRationale.current === ctrl) {
        activeRationale.current = null
        document.title = prevTitle
        setBusyRationale(null)
      }
    }
  }
  const ragAll = async (pending: FindingView[]) => {
    if (!st.result || !pending.length) return
    const ctrl = new AbortController()
    activeRationale.current?.abort()
    activeRationale.current = ctrl
    const prevTitle = document.title
    let current = st.result
    let accepted = 0
    setBusyRationale({ key: 'rag-batch', at: Date.now(), ctrl })
    try {
      for (let i = 0; i < pending.length; i++) {
        const item = pending[i]
        if (ctrl.signal.aborted || useWorkspace.getState().modules[module].result !== current) break
        setBatchProgress({ done: i, total: pending.length, currentId: item.id })
        document.title = `⏳ ${i + 1}/${pending.length} · Cerno`
        const updated = await endpoints.ragRationale(
          {
            session_id: current.review_session_id,
            expected_analysis_sha256: current.analysis_sha256,
            expected_rag_rationales_sha256: current.rag_rationales?.bundle_sha256 ?? null,
            finding_id: item.id,
            profile: 'standard',
          },
          { signal: ctrl.signal },
        )
        if (activeRationale.current !== ctrl) break
        current = updated
        patchResult(module, updated)
        if (updated.rag_rationales?.attempts?.some((a) => a.finding_id === item.id && a.status === 'llm_draft')) accepted++
      }
      if (!ctrl.signal.aborted) toast.success(`${accepted} / ${pending.length} bulgu için yerel model gerekçesi hazırlandı.`)
    } catch (e) {
      if (e instanceof ApiError && e.kind === 'aborted') toast(`Toplu açıklama durduruldu (${accepted} / ${pending.length} tamamlandı).`)
      else if (e instanceof ApiError && e.kind === 'too_large') toast.error('Bu inceleme için model bütçesi doldu', { description: `${accepted} / ${pending.length} bulgu açıklandı; kalanlar kaynaklı gerekçeyle gösterilir.` })
      else if (e instanceof ApiError && e.kind === 'busy') toast.error('Model meşgul', { description: 'Başka bir istek işleniyor. Birkaç saniye sonra yeniden deneyin.' })
      else toast.error('Toplu açıklama tamamlanamadı', { description: errorMessage(e) })
    } finally {
      if (activeRationale.current === ctrl) {
        activeRationale.current = null
        document.title = prevTitle
        setBatchProgress(null)
        setBusyRationale(null)
      }
    }
  }
  const handlers: RationaleHandlers = {
    busyKey: busyRationale?.key ?? null,
    startedAt: busyRationale?.at ?? null,
    batchProgress,
    cancel: () => busyRationale?.ctrl.abort(),
    modelAvailable: model.data ? modelOk : undefined,
    model:
      cfg.section && module !== 'payment'
        ? (f: FindingView, a: Argument) =>
            st.result &&
            callRationale(
              `model:${f.id}:${a.id}`,
              (signal) =>
                endpoints.modelRationale(
                  {
                    session_id: st.result!.review_session_id,
                    expected_analysis_sha256: st.result!.analysis_sha256,
                    expected_model_rationales_sha256: st.result!.model_rationales?.bundle_sha256 ?? null,
                    section: cfg.section!,
                    finding_id: f.id,
                    argument_id: a.id,
                    execution_profile: 'standard',
                  },
                  { signal },
                ),
              'Gerekçe taslağı',
            )
        : undefined,
    rag:
      module === 'procurement'
        ? (f: FindingView) =>
            st.result &&
            callRationale(
              `rag:${f.id}`,
              (signal) =>
                endpoints.ragRationale(
                  {
                    session_id: st.result!.review_session_id,
                    expected_analysis_sha256: st.result!.analysis_sha256,
                    expected_rag_rationales_sha256: st.result!.rag_rationales?.bundle_sha256 ?? null,
                    finding_id: f.id,
                    profile: 'standard',
                  },
                  { signal },
                ),
              'Yazılı açıklama',
            )
        : undefined,
    ragAll: module === 'procurement' ? ragAll : undefined,
    exportCard: (f) => st.result && quickExport({ kind: 'review', title: st.title || cfg.title, result: st.result }, module, 'pdf', 'cards', [f.id]),
  }

  useEffect(() => {
    if (st.result) setExportTarget({ kind: 'review', title: st.title || cfg.title, result: st.result, input: cfg.build(st) })
    else setExportTarget(null)
    return () => setExportTarget(null)
  }, [st.result, st.title])

  const exp = (format: 'pdf' | 'docx' | 'xlsx', template: 'full' | 'summary' | 'request') =>
    st.result ? quickExport({ kind: 'review', title: st.title || cfg.title, result: st.result, input: cfg.build(st) }, module, format, template) : toast('Önce incelemeyi çalıştırın.')

  useEffect(() => {
    setPageActions([
      { id: 'run', label: 'İncelemeyi başlat', icon: <Play />, shortcut: 'mod+enter', run: () => runReview() },
      { id: 'save', label: 'İncelemeyi kaydet', icon: <Save />, shortcut: 'mod+s', run: openSave, disabled: !st.result },
      { id: 'upload', label: 'Dosya yükle', icon: <Upload />, shortcut: 'mod+o', run: () => setOpenFile((n) => n + 1) },
      { id: 'example', label: 'Örnekle dene', icon: <Sparkles />, run: () => guard(() => void loadExample()) },
      { id: 'pdf', label: 'PDF rapor indir', icon: <FileDown />, run: () => exp('pdf', 'full'), disabled: !st.result },
      { id: 'docx', label: 'Word rapor indir', icon: <FileText />, run: () => exp('docx', 'full'), disabled: !st.result },
      { id: 'xlsx', label: 'Excel çalışma kitabı indir', icon: <FileSpreadsheet />, run: () => exp('xlsx', 'full'), disabled: !st.result },
      { id: 'request', label: 'Eksik belge talep yazısı (Word)', icon: <Mail />, run: () => exp('docx', 'request'), disabled: !st.result },
      { id: 'edit', label: 'Verileri düzenle', icon: <Pencil />, run: () => { setInputsOpen(true); setTimeout(() => inputsRef.current?.scrollIntoView({ behavior: 'smooth' }), 50) } },
      { id: 'reset', label: 'Yeni inceleme', icon: <Plus />, run: () => nav(`${cfg.route}?new=1`) },
    ])
    return () => setPageActions([])
  }, [st.result, st.savedCaseId, module])

  useHotkeys(
    {
      'mod+enter': () => !running && runReview(),
      'mod+s': openSave,
      'mod+o': () => setOpenFile((n) => n + 1),
      'mod+z': (e) => !isTyping(e) && undo(module),
      'mod+y': (e) => !isTyping(e) && redo(module),
      'mod+shift+z': (e) => !isTyping(e) && redo(module),
    },
    [running, st.result, st.savedCaseId, module],
  )

  const steps = [
    { label: 'Hazırla', state: totalRows ? 'done' : 'current' },
    { label: 'İncele', state: st.result ? 'done' : totalRows ? 'current' : 'todo' },
    { label: 'Açıkla', state: st.result ? (st.result.model_rationales || st.result.rag_rationales || st.result.process_review ? 'done' : 'current') : 'todo' },
    { label: 'Kaydet', state: st.savedCaseId ? 'done' : st.result ? 'current' : 'todo' },
  ] as const

  const procurementExamples = (examples.data?.items ?? []).filter((e) => e.id !== 'local-empty')

  return (
    <Page wide>
      <PageHeader
        eyebrow={
          <>
            <Icon className="size-3.5 text-brass" /> {cfg.short}
            {st.source && (
              <Badge tone={st.source.kind === 'example' ? 'brass' : 'neutral'} className="ml-2 normal-case tracking-normal">
                {st.source.kind === 'example' ? 'Örnek veri · sentetik' : st.source.kind === 'file' ? 'Dosya' : st.source.kind === 'case' ? 'Kayıttan' : st.source.kind === 'draft' ? 'Taslak' : 'Boş'} · {st.source.label}
              </Badge>
            )}
          </>
        }
        title={cfg.title}
        lead={cfg.lead}
        actions={
          <>
            <Menu>
              <MenuTrigger asChild>
                <Button icon={<Sparkles />}>
                  Örnekle dene <ChevronDown className="opacity-60" />
                </Button>
              </MenuTrigger>
              <MenuContent className="max-h-96 overflow-y-auto">
                <MenuLabel>Sentetik örnekler</MenuLabel>
                {module === 'procurement'
                  ? procurementExamples.map((e) => (
                      <MenuItem key={e.id} onSelect={() => guard(() => void loadExample(e.id))}>
                        {e.title}
                      </MenuItem>
                    ))
                  : module === 'payment'
                    ? PAYMENT_EXAMPLES.map((p) => (
                        <MenuItem key={p.kind} onSelect={() => guard(() => void loadExample(p.kind))}>
                          {p.label}
                        </MenuItem>
                      ))
                    : (
                      <MenuItem onSelect={() => guard(() => void loadExample())}>{cfg.short} örneğiyle dene</MenuItem>
                    )}
              </MenuContent>
            </Menu>
            <Menu>
              <MenuTrigger asChild>
                <Button icon={<FileSpreadsheet />}>
                  Şablon <ChevronDown className="opacity-60" />
                </Button>
              </MenuTrigger>
              <MenuContent>
                {module === 'procurement' || module === 'payment' ? (
                  <>
                    <MenuItem icon={<FileSpreadsheet />} onSelect={() => downloadUrl(endpoints.templateUrl('blank'))}>Boş Excel şablonu</MenuItem>
                    <MenuItem icon={<FileSpreadsheet />} onSelect={() => downloadUrl(endpoints.templateUrl('example'))}>Doldurulmuş Excel örneği</MenuItem>
                  </>
                ) : module === 'budget' ? (
                  <>
                    <MenuItem icon={<FileSpreadsheet />} onSelect={() => downloadUrl(endpoints.module.budgetTemplateUrl('blank'))}>Boş Excel şablonu</MenuItem>
                    <MenuItem icon={<FileSpreadsheet />} onSelect={() => downloadUrl(endpoints.module.budgetTemplateUrl('example'))}>Doldurulmuş Excel örneği</MenuItem>
                  </>
                ) : (
                  <MenuItem icon={<FileText />} onSelect={() => downloadUrl(endpoints.module.exampleUrl(cfg.moduleId!))}>Örnek JSON indir</MenuItem>
                )}
                <MenuSep />
                <MenuItem
                  icon={<Database />}
                  onSelect={() => {
                    const blob = new Blob([JSON.stringify(cfg.build(st), null, 2)], { type: 'application/json' })
                    import('@/lib/download').then((d) => d.saveBlob(blob, `${fmt.slug(st.title || cfg.title)}.json`))
                  }}
                  disabled={!totalRows}
                >
                  Bu kayıtları JSON indir
                </MenuItem>
              </MenuContent>
            </Menu>
            <Button variant="ghost" icon={<Plus />} onClick={() => nav(`${cfg.route}?new=1`)}>
              Yeni
            </Button>
          </>
        }
      >
        <Stepper steps={steps as any} />
      </PageHeader>

      <div className="space-y-6">
        {draft && !totalRows && !st.result && (
          <Notice
            tone="brass"
            title="Kaydedilmemiş bir taslağınız var"
            action={
              <div className="flex gap-2">
                <Button size="sm" variant="ghost" onClick={() => { clearDraft(module); setDraft(null) }}>Sil</Button>
                <Button
                  size="sm"
                  variant="primary"
                  icon={<History />}
                  onClick={() => {
                    patch(module, { tables: draft.tables, context: draft.context, flags: draft.flags, note: draft.note, title: draft.title, provider: draft.provider ?? 'template', process: { ...emptyModule().process, ...draft.process }, source: { kind: 'draft', label: fmt.dateTime(new Date(draft.savedAt).toISOString()) }, dirty: true })
                    setDraft(null)
                    toast.success('Taslak geri yüklendi', { action: { label: 'İncelemeyi başlat', onClick: () => runReview() } })
                  }}
                >
                  Taslağı geri yükle
                </Button>
              </div>
            }
          >
            {draft.rowCount} kayıt · {fmt.relative(new Date(draft.savedAt).toISOString())} otomatik saklandı.
          </Notice>
        )}

        {sessionWarn && (
          <Notice
            tone="warning"
            title="İnceleme oturumu yakında sona erecek"
            action={<Button size="sm" icon={<RotateCw />} onClick={() => runReview({ skipValidation: true })}>Oturumu tazele</Button>}
          >
            Sunucu inceleme oturumunu bir saat saklar. Kaydetmek veya model açıklaması istemek için oturumu aynı girdiyle tazeleyin.
          </Notice>
        )}

        <section ref={inputsRef} aria-labelledby="prep" className="scroll-mt-24">
          <button
            type="button"
            onClick={() => setInputsOpen((o) => !o)}
            aria-expanded={inputsOpen}
            className="mb-3 flex w-full items-center justify-between gap-3 text-left"
          >
            <span>
              <span className="eyebrow">Adım 1</span>
              <span id="prep" className="mt-0.5 block text-lg font-bold text-ink">Kayıtları hazırla</span>
              {isUser && (
                <span className="mt-1 block text-sm font-normal text-muted">
                  {"Başlamak için üstten Örnekle dene'yi seçin ya da Şablon'u indirip kendi kayıtlarınızla doldurun."}
                </span>
              )}
            </span>
            <span className="flex items-center gap-3 text-sm text-muted">
              {totalRows > 0 && <span className="tnum">{totalRows} kayıt</span>}
              {issues.length > 0 && <Badge tone="critical" dot>{issues.length} sorun</Badge>}
              {st.dirty && st.result && <Badge tone="warning" dot>Değişti · yeniden inceleyin</Badge>}
              <ChevronDown className={cn('size-5 transition-transform', inputsOpen && 'rotate-180')} />
            </span>
          </button>

          {inputsOpen && (
            <div className="space-y-6 animate-fade">
              <div className="grid gap-6 xl:grid-cols-[1fr_1.6fr]">
                <Card className="p-5">
                  <p className="eyebrow mb-3">Dosya yükle</p>
                  <ImportPanel
                    accepts={cfg.accepts}
                    limits={cfg.limits}
                    onFile={onFile}
                    busy={importBusy}
                    issues={importIssues}
                    warnings={importWarnings}
                    onClearIssues={() => setImportIssues([])}
                    openSignal={openFile}
                  />
                  {module === 'procurement' && (
                    <p className="mt-3 border-t border-line pt-3 text-xs text-muted">
                      Binlerce faturalık bir akışı öğrenilmiş modelle taramak için Araştırma bölümündeki{' '}
                      <Link className="font-semibold text-brass underline" to="/canli-fatura-analizi">
                        Canlı fatura analizini
                      </Link>{' '}
                      açın.
                    </p>
                  )}
                </Card>
                <Card className="p-5">
                  <p className="eyebrow mb-3">Bağlam ve kapsam</p>
                  <ContextForm value={st.context} onChange={(c) => patch(module, { context: c, dirty: !!st.result || st.dirty })} showAcceptance={module === 'procurement'} />
                </Card>
              </div>

              <Card className="overflow-hidden">
                <Tabs value={tab} onValueChange={setTab}>
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-3">
                    <TabsList className="border-b-0">
                      {cfg.tables.map((t) => (
                        <TabsTrigger key={t.key} value={t.key} count={(st.tables[t.key] ?? []).length}>
                          {t.label}
                          {(issuesByTable[t.key]?.length ?? 0) > 0 && <span className="size-1.5 rounded-full bg-critical" aria-label="sorun var" />}
                        </TabsTrigger>
                      ))}
                    </TabsList>
                    <div className="flex items-center gap-1 py-2">
                      <Button size="icon-sm" variant="ghost" aria-label="Geri al" onClick={() => undo(module)} disabled={!st.past.length}><Undo2 /></Button>
                      <Button size="icon-sm" variant="ghost" aria-label="Yinele" onClick={() => redo(module)} disabled={!st.future.length}><Redo2 /></Button>
                    </div>
                  </div>
                  {cfg.tables.map((t) => (
                    <TabsContent key={t.key} value={t.key}>
                      <RecordGrid
                        def={t}
                        rows={st.tables[t.key] ?? []}
                        onChange={(rows, o) => setTables(module, { ...useWorkspace.getState().modules[module].tables, [t.key]: rows as Row[] }, o)}
                        issues={issuesByTable[t.key] ?? []}
                        refIds={refIds}
                        highlight={highlight[t.key]}
                        changed={changed[t.key]}
                        selectedId={sel?.table === t.key ? sel.id : null}
                        onSelectRow={(id) => setSel(id ? { table: t.key, id } : null)}
                      />
                      {t.completeFlag && (
                        <div className="border-t border-line px-4 py-3">
                          <Switch
                            id={`flag-${t.completeFlag.key}`}
                            checked={!!st.flags[t.completeFlag.key]}
                            onChange={(v) => patch(module, { flags: { ...st.flags, [t.completeFlag!.key]: v }, dirty: !!st.result || st.dirty })}
                            label={<Term id="tamlik">{t.completeFlag.label}</Term>}
                            description="Beyan edilmezse eksik kayıt olumsuz kanıt sayılmaz."
                          />
                        </div>
                      )}
                    </TabsContent>
                  ))}
                </Tabs>
              </Card>

              <div className="grid gap-6 lg:grid-cols-2">
                {module === 'procurement' && (
                  <Card className="p-5">
                    <Field label="İstisna veya açıklama notu" htmlFor="note" optional hint="İncelemeye eşlik eden kısa açıklama; en fazla 1000 karakter.">
                      <Textarea id="note" value={st.note} maxLength={1000} onChange={(e) => patch(module, { note: e.target.value })} />
                    </Field>
                  </Card>
                )}
                {module !== 'budget' && (
                  <Card className="p-5">
                    <p className="eyebrow mb-2 flex items-center gap-1.5"><Cpu className="size-3.5" /> Yerel model</p>
                    <Switch
                      id="provider"
                      checked={st.provider === 'ollama'}
                      onChange={(v) => patch(module, { provider: v ? 'ollama' : 'template', dirty: !!st.result || st.dirty })}
                      label="Yerel model dayanak ve belge önceliğini seçsin"
                      description={modelOk ? 'Model hazır. İnceleme birkaç dakika sürebilir.' : 'Model hazır değil; kapalıyken kural tabanlı seçim kullanılır.'}
                      disabled={!modelOk}
                    />
                  </Card>
                )}
              </div>
            </div>
          )}

          <div className="sticky bottom-3 z-30 mt-6" data-no-print>
            <div className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface/95 p-3 shadow-float backdrop-blur">
              <div className="flex min-w-0 flex-1 items-center gap-3 px-2 text-sm">
                {issues.length ? (
                  <span className="flex items-center gap-2 font-semibold text-critical">
                    <CircleAlert className="size-4" /> {issues.length} alan düzeltilmeli
                  </span>
                ) : totalRows ? (
                  <span className="flex items-center gap-2 text-ink-2">
                    <Check className="size-4 text-good" /> {totalRows} kayıt hazır
                  </span>
                ) : (
                  <span className="text-muted">Kayıt ekleyin, dosya yükleyin veya bir örnek seçin.</span>
                )}
                {st.result && !st.dirty && <span className="hidden text-xs text-muted sm:inline">· Son çalıştırma {fmt.time(st.resultAt)}</span>}
              </div>
              {running ? (
                <>
                  <span className="tnum font-mono text-xs text-muted">{fmt.duration(now - running.at)}</span>
                  <Button variant="ghost" onClick={() => running.ctrl.abort()}>İptal</Button>
                  <Button variant="primary" loading>İnceleniyor…</Button>
                </>
              ) : (
                <Button variant="primary" size="lg" icon={st.result ? <RotateCw /> : <Play />} shortcut="Ctrl ↵" onClick={() => runReview()} disabled={!totalRows && module !== 'procurement'}>
                  {st.result ? (st.dirty ? 'Değişikliklerle yeniden incele' : 'Yeniden incele') : 'İncelemeyi başlat'}
                </Button>
              )}
            </div>
          </div>
        </section>

        {st.result && (
          <section ref={resultsRef} aria-labelledby="results" className="scroll-mt-24 space-y-6 pb-28">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <span className="eyebrow">Adım 2</span>
                <h2 id="results" className="mt-0.5 text-lg font-bold text-ink">{cfg.title} sonuçları</h2>
              </div>
              <div className="flex items-center gap-2 text-xs text-muted">
                <Clock className="size-3.5" /> {fmt.dateTime(new Date(st.resultAt ?? Date.now()).toISOString())}
                {st.savedCaseId && (
                  <Button size="sm" variant="link" onClick={() => nav(`/dosyalar/${st.savedCaseId}`)}>
                    Kayıtlı · aç <ArrowRight />
                  </Button>
                )}
              </div>
            </div>

            {isUser && (
              <Notice tone="info" title="Sonuçları nasıl okumalı?">
                İnceleme adayı: kayıtlarda açıklanması gereken bir fark var. Eksik kanıt: karar için belge eksik. Her bulguyu açıp kanıt kayıtlarını ve mevzuat dayanağını kontrol edin; sonuç hukuki karar değildir.
              </Notice>
            )}

            <Card className={cn('grid gap-6 p-5 sm:grid-cols-3', isUser ? 'grid-cols-1' : 'grid-cols-2 lg:grid-cols-5')}>
              <Stat label="İnceleme adayı" value={sum.candidates} tone="serious" />
              <Stat label="Eksik kanıt" value={sum.insufficient} tone="warning" />
              {!isUser && <Stat label={<Term id="kosullu">Koşullu şüphe</Term>} value={sum.conditional} tone="critical" />}
              <Stat label="Çalışan kontrol" value={sum.checks} hint={`${sum.quiet} kontrolde işaret yok`} />
              {!isUser && (
                <Stat
                  label="Önceki çalıştırmaya göre"
                  value={diff ? `${[...diff.kinds.values()].filter((k) => k === 'new').length} yeni` : '—'}
                  hint={diff ? `${[...diff.kinds.values()].filter((k) => k === 'changed').length} değişen · ${diff.resolved.length} kaybolan` : 'İlk çalıştırma'}
                />
              )}
            </Card>

            {limitations.length > 0 && (
              <details className="rounded-lg border border-line bg-surface px-5 py-3 text-sm">
                <summary className="cursor-pointer font-semibold text-ink">Bu incelemenin sınırları · {limitations.length}</summary>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
                  {limitations.map((l, i) => <li key={i}>{l}</li>)}
                </ul>
              </details>
            )}

            <Card className="overflow-hidden">
              <Tabs value={effectiveResultsTab} onValueChange={setResultsTab}>
                <div className="px-3">
                  <TabsList className="border-b-0">
                    <TabsTrigger value="findings" count={views.length}>Bulgular</TabsTrigger>
                    <TabsTrigger value="checks" count={checks.length}>Kontroller</TabsTrigger>
                    {!isUser && module === 'procurement' && <TabsTrigger value="process">Süreç ve ML</TabsTrigger>}
                    {!isUser && <TabsTrigger value="steps">Çalışan adımlar</TabsTrigger>}
                  </TabsList>
                </div>
                <div className="border-t border-line">
                  <TabsContent value="findings">
                    <FindingsWorkspace views={views} result={st.result} handlers={handlers} diff={diff?.kinds} resolved={diff?.resolved} />
                  </TabsContent>
                  <TabsContent value="checks">
                    <ChecksTable checks={checks} />
                  </TabsContent>
                  {!isUser && module === 'procurement' && (
                    <TabsContent value="process" className="p-4">
                      <ProcessPanel result={st.result} />
                    </TabsContent>
                  )}
                  {!isUser && (
                    <TabsContent value="steps" className="p-5">
                      <StepsRan result={st.result} module={module} views={views} />
                    </TabsContent>
                  )}
                </div>
              </Tabs>
            </Card>
            <Disclaimer />
          </section>
        )}
      </div>

      {st.result && (
        <div className={cn('pointer-events-none fixed inset-x-0 bottom-4 z-30 flex justify-center px-4', collapsed ? 'lg:left-[4.5rem]' : 'lg:left-64')} data-no-print>
          <div className="pointer-events-auto flex max-w-full items-center gap-1 overflow-x-auto rounded-xl border border-shell-line bg-shell p-1.5 text-shell-ink shadow-float" role="toolbar" aria-label="İnceleme işlemleri">
            <Button variant="brass" size="sm" icon={st.savedCaseId ? <Check /> : <Save />} onClick={openSave} shortcut={st.savedCaseId ? undefined : 'Ctrl S'}>
              {st.savedCaseId ? 'Kaydedildi' : 'Kaydet'}
            </Button>
            <span className="mx-1 h-5 w-px shrink-0 bg-shell-line" />
            <Button variant="shell" size="sm" icon={<FileDown />} onClick={() => exp('pdf', 'full')}>PDF</Button>
            <Button variant="shell" size="sm" icon={<FileText />} onClick={() => exp('docx', 'full')}>Word</Button>
            <Button variant="shell" size="sm" icon={<FileSpreadsheet />} onClick={() => exp('xlsx', 'full')}>Excel</Button>
            <Tip content="Eksik belge talep yazısı (Word)">
              <Button variant="shell" size="sm" icon={<Mail />} onClick={() => exp('docx', 'request')} aria-label="Belge talep yazısı">
                <span className="hidden 2xl:inline">Belge talep yazısı</span>
              </Button>
            </Tip>
            <Tip content="Yazdır">
              <Button variant="shell" size="sm" icon={<Printer />} onClick={() => window.print()} aria-label="Yazdır" />
            </Tip>
            <Tip content="Tüm dışa aktarma seçenekleri · Ctrl E">
              <Button variant="shell" size="sm" icon={<MoreHorizontal />} onClick={() => useActions.getState().setExportOpen(true)} aria-label="Diğer dışa aktarma seçenekleri" />
            </Tip>
            <span className="mx-1 h-5 w-px shrink-0 bg-shell-line" />
            <Tip content="Verileri düzenle">
              <Button variant="shell" size="sm" icon={<Pencil />} aria-label="Verileri düzenle" onClick={() => { setInputsOpen(true); setTimeout(() => inputsRef.current?.scrollIntoView({ behavior: 'smooth' }), 50) }}>
                <span className="hidden 2xl:inline">Verileri düzenle</span>
              </Button>
            </Tip>
            <Button variant="shell" size="sm" icon={<RotateCw />} onClick={() => runReview()} loading={!!running}>
              Yeniden incele
            </Button>
          </div>
        </div>
      )}

      <SaveDialog open={saveOpen} onOpenChange={setSaveOpen} defaultTitle={st.title || `${cfg.title} · ${fmt.date(fmt.today())}`} onSave={save} saving={saving} />
      <Dialog
        open={!!confirmReplace}
        onOpenChange={(o) => !o && setConfirmReplace(null)}
        title="Kaydedilmemiş çalışma var"
        description="Yeni kaynak açılırsa mevcut çalışma bu ekrandan kaldırılır. Korumak için önce inceleyip kaydedin veya girdileri JSON olarak indirin."
        size="sm"
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmReplace(null)}>Vazgeç</Button>
            {st.result && !st.savedCaseId && (
              <Button onClick={() => { setConfirmReplace(null); openSave() }} icon={<Save />}>Önce kaydet</Button>
            )}
            <Button
              variant="primary"
              onClick={() => {
                const fn = confirmReplace
                setConfirmReplace(null)
                fn?.()
              }}
            >
              Yine de aç
            </Button>
          </>
        }
      />
      <span className="sr-only">{actorName()}</span>
    </Page>
  )
}

function StepsRan({ result, module, views }: { result: AnalysisResult; module: ModuleKey; views: FindingView[] }) {
  const modelDrafts = (result.model_rationales?.attempts ?? []).filter((a) => a.mode === 'llm_draft').length
  const ragDrafts = (result.rag_rationales?.attempts ?? []).filter((a) => a.status === 'llm_draft').length
  const rows: [string, string, boolean][] = [
    ['Kural tabanlı kontroller', `${checkViews(result, module).length} kontrol çalıştı`, true],
    ['Mevzuat eşlemesi', result.legal_reasoning ? `${Object.entries(result.legal_reasoning.coverage ?? {}).map(([k, v]) => `${v} ${k === 'conditional_concern' ? 'koşullu' : k === 'no_legal_basis' ? 'eşlemesiz' : k === 'insufficient_basis' ? 'eksik dayanak' : 'bağlam'}`).join(' · ')}` : 'Modül dayanakları', true],
    ['Süreç ve ML', result.process_review ? `${result.process_review.processes.length} süreç · ${result.process_review.findings.length} bulgu` : 'Çalıştırılmadı', !!result.process_review],
    ['Model gerekçe taslakları', modelDrafts ? `${modelDrafts} kabul edilen taslak` : 'İstenmedi', modelDrafts > 0],
    ['Yazılı açıklamalar', ragDrafts ? `${ragDrafts} açıklama` : 'İstenmedi', ragDrafts > 0],
    ['Sonuç', `${views.length} inceleme adayı`, true],
  ]
  return (
    <ul className="divide-y divide-line rounded-lg border border-line">
      {rows.map(([t, d, ok]) => (
        <li key={t} className="flex items-center gap-4 px-4 py-3 text-sm">
          <span className={cn('grid size-6 place-items-center rounded-full', ok ? 'bg-good-soft text-good' : 'bg-surface-2 text-muted')}>
            {ok ? <Check className="size-3.5" /> : <span className="size-1.5 rounded-full bg-current" />}
          </span>
          <span className="w-56 font-semibold text-ink">{t}</span>
          <span className="text-muted">{d}</span>
        </li>
      ))}
    </ul>
  )
}
