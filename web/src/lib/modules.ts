import type { AnalysisResult, Context, ModuleKey, ModuleReview, Row } from './api/types'
import {
  BUDGET_TABLES,
  CONTRACT_TABLES,
  CONTRACTS,
  INCREASES,
  NOTICES,
  PAYMENT_TABLES,
  PROCUREMENT_TABLES,
  SCOPES,
  APPROPRIATIONS,
  SPENDING,
  OPINIONS,
  TENDER_TABLES,
  TENDERS,
  TRANSFERS,
  flatten,
  nest,
  serialiseRow,
  type TableDef,
} from './schema'
import type { ModuleState } from '@/stores/workspace'
import type { ModuleId } from './api/endpoints'

export interface ModuleConfig {
  key: ModuleKey
  route: string
  title: string
  short: string
  lead: string
  icon: string
  tables: TableDef[]
  flagKeys: { key: string; label: string }[]
  build: (s: ModuleState) => unknown
  load: (input: any) => Pick<ModuleState, 'tables' | 'context' | 'flags' | 'note'>
  reviewKey?: 'tender_review' | 'contract_review' | 'payment_review' | 'budget_review'
  moduleId?: ModuleId
  section?: 'main' | 'tender' | 'contract' | 'budget'
  limits: string
  accepts: string
}

function tablesOf(defs: TableDef[], input: any): Record<string, Row[]> {
  const out: Record<string, Row[]> = {}
  for (const d of defs) out[d.key] = Array.isArray(input?.[d.key]) ? (input[d.key] as Row[]).map((r) => ({ ...r })) : []
  return out
}

function flagsOf(input: any, keys: string[]) {
  const f: Record<string, boolean> = {}
  for (const k of keys) f[k] = !!input?.[k]
  return f
}

const ctx = (c: any): Context => ({ ...c })

const PROC_FLAGS = PROCUREMENT_TABLES.filter((t) => t.completeFlag).map((t) => t.completeFlag!)
const PAY_FLAGS = PAYMENT_TABLES.filter((t) => t.completeFlag).map((t) => t.completeFlag!)

export const MODULES: Record<ModuleKey, ModuleConfig> = {
  procurement: {
    key: 'procurement',
    route: '/satin-alma-inceleme',
    title: 'Satın alma incelemesi',
    short: 'İnceleme',
    lead: 'Sipariş, fatura, kabul ve ödeme kayıtlarını birleştirin; her bulguyu dayanağıyla inceleyin.',
    icon: 'search-check',
    tables: PROCUREMENT_TABLES,
    flagKeys: PROC_FLAGS,
    section: 'main',
    limits: 'Excel veya JSON · en fazla 1 MB · ana tablolarda 200, kalemlerde 400 satır',
    accepts: '.xlsx,.json',
    build: (s) => {
      const body: Record<string, unknown> = { context: s.context }
      for (const d of PROCUREMENT_TABLES) body[d.key] = (s.tables[d.key] ?? []).map((r) => serialiseRow(d, r))
      for (const f of PROC_FLAGS) body[f.key] = !!s.flags[f.key]
      body.exception_note = s.note
      body.provider = s.provider
      return body
    },
    load: (input) => ({
      tables: tablesOf(PROCUREMENT_TABLES, input),
      context: ctx(input.context),
      flags: flagsOf(
        input,
        PROC_FLAGS.map((f) => f.key),
      ),
      note: input.exception_note ?? '',
    }),
  },
  tender: {
    key: 'tender',
    route: '/ihale-inceleme',
    title: 'İhale süreci',
    short: 'İhale',
    lead: 'İhale kararı onayı, isteklilere bildirim ve sözleşme imzası arasındaki sırayı ve 4734 m.41 bekleme süresini inceleyin.',
    icon: 'landmark',
    tables: TENDER_TABLES,
    flagKeys: [],
    reviewKey: 'tender_review',
    moduleId: 'tender',
    section: 'tender',
    limits: 'JSON · en fazla 1 MB · 40 ihale, toplam 400 bildirim',
    accepts: '.json',
    build: (s) => ({
      format: 'procurement_tender_v1',
      context: s.context,
      provider: s.provider,
      tenders: nest(TENDERS, [NOTICES], s.tables),
    }),
    load: (input) => ({ tables: flatten(TENDERS, [NOTICES], input.tenders ?? []), context: ctx(input.context), flags: {}, note: '' }),
  },
  contract: {
    key: 'contract',
    route: '/sozlesme-inceleme',
    title: 'Sözleşme uygulaması',
    short: 'Sözleşme',
    lead: '4735 m.24 birikimli iş artışını ve m.16 devir koşullarını kayıtlarla karşılaştırın.',
    icon: 'file-check',
    tables: CONTRACT_TABLES,
    flagKeys: [],
    reviewKey: 'contract_review',
    moduleId: 'contract',
    section: 'contract',
    limits: 'JSON · en fazla 1 MB · 40 sözleşme, toplam 400 artış/devir',
    accepts: '.json',
    build: (s) => ({
      format: 'procurement_contract_v1',
      context: s.context,
      provider: s.provider,
      contracts: nest(CONTRACTS, [INCREASES, TRANSFERS], s.tables),
    }),
    load: (input) => ({
      tables: flatten(CONTRACTS, [INCREASES, TRANSFERS], input.contracts ?? []),
      context: ctx(input.context),
      flags: {},
      note: '',
    }),
  },
  payment: {
    key: 'payment',
    route: '/odeme-mutabakat',
    title: 'Banka / ERP mutabakatı',
    short: 'Mutabakat',
    lead: 'Banka hareketlerini ERP ödeme dağıtımları ve faturalarla eşleştirin; tutar, taraf ve eksik bağlantıları görün.',
    icon: 'wallet',
    tables: PAYMENT_TABLES,
    flagKeys: PAY_FLAGS,
    reviewKey: 'payment_review',
    moduleId: 'payment',
    limits: 'Excel veya JSON · en fazla 1 MB · 200 satır, 400 bağlantı',
    accepts: '.xlsx,.json',
    build: (s) => {
      const body: Record<string, unknown> = { format: 'procurement_payment_v1', context: s.context, provider: s.provider }
      for (const d of PAYMENT_TABLES) body[d.key] = (s.tables[d.key] ?? []).map((r) => serialiseRow(d, r))
      for (const f of PAY_FLAGS) body[f.key] = !!s.flags[f.key]
      return body
    },
    load: (input) => ({
      tables: tablesOf(PAYMENT_TABLES, input),
      context: ctx(input.context),
      flags: flagsOf(
        input,
        PAY_FLAGS.map((f) => f.key),
      ),
      note: '',
    }),
  },
  budget: {
    key: 'budget',
    route: '/yillik-alim-siniri',
    title: 'Yıllık alım sınırı',
    short: 'Yıllık sınır',
    lead: '21/f ve 22/d yıllık harcamalarını ödenek ve Kurul görüşleriyle tarih kesitleri hâlinde inceleyin (4734 m.62/ı).',
    icon: 'hand-coins',
    tables: BUDGET_TABLES,
    flagKeys: [],
    reviewKey: 'budget_review',
    moduleId: 'budget',
    section: 'budget',
    limits: 'Excel veya JSON · en fazla 1 MiB · 40 grup; grup başına 100 ödenek, 1.000 harcama, 100 görüş',
    accepts: '.xlsx,.json',
    build: (s) => ({
      format: 'procurement_annual_budget_v1',
      context: s.context,
      provider: s.provider,
      scopes: nest(SCOPES, [APPROPRIATIONS, SPENDING, OPINIONS], s.tables),
    }),
    load: (input) => ({
      tables: flatten(SCOPES, [APPROPRIATIONS, SPENDING, OPINIONS], input.scopes ?? []),
      context: ctx(input.context),
      flags: {},
      note: '',
    }),
  },
}

export const MODULE_LIST: ModuleConfig[] = [
  MODULES.procurement,
  MODULES.tender,
  MODULES.contract,
  MODULES.payment,
  MODULES.budget,
]

export function moduleOfResult(r: AnalysisResult): ModuleKey {
  if (r.tender_review) return 'tender'
  if (r.contract_review) return 'contract'
  if (r.payment_review) return 'payment'
  if (r.budget_review) return 'budget'
  return 'procurement'
}

export function moduleReview(r: AnalysisResult | null, key?: ModuleConfig['reviewKey']): ModuleReview | null {
  if (!r || !key) return null
  return (r[key] as ModuleReview | undefined) ?? null
}

export function rowCount(tables: Record<string, Row[]>) {
  return Object.values(tables).reduce((n, t) => n + t.length, 0)
}
