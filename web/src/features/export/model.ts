import type { AnalysisResult, ModuleKey, Row } from '@/lib/api/types'
import type { ExportTarget } from '@/stores/actions'
import { checkViews, findingViews, summary, legalLabel, statusLabel, type CheckView, type FindingView } from '@/lib/findings'
import { MODULES } from '@/lib/modules'
import { caseStatus, country, dataOrigin, institutionType, scope, tableLabel, DISCLAIMER } from '@/lib/labels'
import { fmt } from '@/lib/format'
import { usePrefs } from '@/stores/prefs'

export type ExportFormat = 'pdf' | 'docx' | 'xlsx' | 'csv' | 'json' | 'md'
export type TemplateId = 'full' | 'summary' | 'request' | 'cards'
export type SectionId = 'summary' | 'context' | 'findings' | 'facts' | 'evidence' | 'legal' | 'questions' | 'rationales' | 'notes' | 'sources'

export const TEMPLATES: { id: TemplateId; label: string; description: string; formats: ExportFormat[] }[] = [
  { id: 'full', label: 'Tam inceleme raporu', description: 'Kapak, özet, kapsam, her bulgu için olgular, kanıt, mevzuat ve sorular; ekler.', formats: ['pdf', 'docx', 'xlsx', 'md', 'json', 'csv'] },
  { id: 'summary', label: 'Yönetici özeti', description: 'Tek sayfa: sayılar, durum dağılımı, öne çıkan bulgular, açık sorular.', formats: ['pdf', 'docx'] },
  { id: 'request', label: 'Eksik belge talep yazısı', description: 'İlgili birime gönderilecek, düzenlenebilir resmî yazı taslağı.', formats: ['docx', 'pdf'] },
  { id: 'cards', label: 'Bulgu kartları', description: 'Her bulgu ayrı sayfada; toplantı veya dosya eki için.', formats: ['pdf', 'docx'] },
]

export const SECTIONS: { id: SectionId; label: string }[] = [
  { id: 'summary', label: 'Özet' },
  { id: 'context', label: 'Kapsam ve bağlam' },
  { id: 'findings', label: 'Bulgular' },
  { id: 'facts', label: 'Hesaplanan olgular' },
  { id: 'evidence', label: 'Kanıt kayıtları' },
  { id: 'legal', label: 'Mevzuat dayanakları' },
  { id: 'questions', label: 'Sorular ve alternatif açıklamalar' },
  { id: 'rationales', label: 'Model / RAG açıklamaları' },
  { id: 'notes', label: 'Notlar ve işlem geçmişi' },
  { id: 'sources', label: 'Kaynak listesi ve özetler' },
]

export interface ReportModel {
  title: string
  moduleTitle: string
  generatedAt: Date
  identity: { institution: string; unit: string; preparer: string; logo: string | null; paper: 'portrait' | 'landscape' }
  status?: string
  notes?: string
  history?: { at: string; actor: string; kind: string }[]
  caseId?: string
  context: [string, string][]
  stats: { label: string; value: string }[]
  findings: FindingView[]
  checks: CheckView[]
  sources: { id: string; law: string; article: string; title: string; url?: string; verified?: string }[]
  hashes: [string, string][]
  input?: unknown
  result: AnalysisResult
  module: ModuleKey
  disclaimer: string
  recordsOnly: boolean
}

export function buildModel(target: ExportTarget, module: ModuleKey, opts: { recordsOnly?: boolean; only?: string[] } = {}): ReportModel {
  const r = target.result
  const all = findingViews(r, module)
  const findings = opts.only ? all.filter((f) => opts.only!.includes(f.id)) : all
  const checks = checkViews(r, module)
  const s = summary(all, checks)
  const p = usePrefs.getState()
  const c = r.context
  const usedSources = new Set(all.flatMap((f) => f.arguments.map((a) => a.source_id)))
  const reviewKey = MODULES[module].reviewKey
  return {
    title: target.title,
    moduleTitle: MODULES[module].title,
    generatedAt: new Date(),
    identity: { ...p.report, preparer: p.report.preparer || p.actor },
    status: target.status ? caseStatus[target.status as keyof typeof caseStatus] ?? target.status : undefined,
    notes: target.notes,
    history: target.history,
    caseId: target.caseId,
    context: [
      ['İnceleme / işlem tarihi', fmt.dateLong(c.audit_date)],
      ['Kurum türü', institutionType[c.institution_type] ?? c.institution_type],
      ['Ülke', country[c.country] ?? c.country],
      ['4734 kapsamı', scope[c.procurement_scope] ?? c.procurement_scope],
      ['5018 bütçe kapsamı', scope[c.budget_scope] ?? c.budget_scope],
      ['Muayene ve kabul kapsamı', scope[c.acceptance_scope] ?? c.acceptance_scope],
      ['Veri kaynağı', dataOrigin[c.data_origin] ?? c.data_origin],
      ...(c.scope_reference ? ([['Kapsam dayanağı', c.scope_reference]] as [string, string][]) : []),
    ],
    stats: [
      { label: 'İnceleme adayı', value: String(s.candidates) },
      { label: 'Eksik kanıt', value: String(s.insufficient) },
      { label: 'Koşullu aykırılık şüphesi', value: String(s.conditional) },
      { label: 'Çalışan kontrol', value: String(s.checks) },
    ],
    findings,
    checks,
    sources: (r.sources ?? [])
      .filter((x) => usedSources.has(x.id) || module !== 'procurement')
      .map((x) => ({ id: x.id, law: x.law, article: x.article, title: x.title, url: x.url, verified: x.verified_through ?? x.accessed_on })),
    hashes: [
      ['Analiz', r.analysis_sha256],
      ['Vaka', r.case_sha256],
      ...(r.engine_sha256 ? ([['Motor', r.engine_sha256]] as [string, string][]) : []),
    ],
    input: (reviewKey ? r[reviewKey]?.input : undefined) ?? target.input,
    result: r,
    module,
    disclaimer: DISCLAIMER,
    recordsOnly: !!opts.recordsOnly,
  }
}

export function requestItems(m: ReportModel) {
  const groups: { finding: FindingView; items: string[]; records: string[] }[] = []
  for (const f of m.findings) {
    const items = [...new Set([...f.questions.map((q) => q.text), ...f.missing])]
    if (!items.length) continue
    groups.push({
      finding: f,
      items,
      records: [...new Set(f.evidence.map((e) => `${tableLabel[e.table] ?? e.table} ${String(e.record.id ?? e.id)}`))],
    })
  }
  return groups
}

export function inputTables(input: unknown): { name: string; rows: Row[] }[] {
  if (!input || typeof input !== 'object') return []
  const out: { name: string; rows: Row[] }[] = []
  const walk = (obj: Record<string, unknown>, prefix = '') => {
    for (const [k, v] of Object.entries(obj)) {
      if (Array.isArray(v) && v.length && typeof v[0] === 'object') {
        const rows = v.map((r) => {
          const flat: Row = {}
          for (const [kk, vv] of Object.entries(r as Row)) {
            if (Array.isArray(vv) && vv.length && typeof vv[0] === 'object') walkChild(kk, vv as Row[], String((r as Row).id ?? ''))
            else flat[kk] = vv as unknown
          }
          return flat
        })
        out.push({ name: prefix + (tableLabel[k] ?? k), rows })
      }
    }
  }
  const children = new Map<string, Row[]>()
  const walkChild = (k: string, rows: Row[], parent: string) => {
    const list = children.get(k) ?? []
    list.push(...rows.map((r) => ({ üst_kayıt: parent, ...r })))
    children.set(k, list)
  }
  walk(input as Record<string, unknown>)
  for (const [k, rows] of children) out.push({ name: tableLabel[k] ?? k, rows })
  return out
}

export const fileBase = (m: ReportModel, suffix: string) => `${fmt.slug(m.title)}-${suffix}-${fmt.today()}`

// Walk only the original input. Never read findings, model prose or review state.
export function recordEntries(input: unknown): [string, string][] {
  const rows: [string, string][] = []
  const walk = (value: unknown, path: string) => {
    if (value !== null && typeof value === 'object' && Object.keys(value).length) {
      for (const [key, child] of Object.entries(value)) walk(child, Array.isArray(value) ? `${path}[${key}]` : path ? `${path}.${key}` : key)
    } else rows.push([path || 'girdi', typeof value === 'string' ? value : JSON.stringify(value) ?? ''])
  }
  walk(input, '')
  return rows
}

export const labelFor = { status: statusLabel, legal: legalLabel }
