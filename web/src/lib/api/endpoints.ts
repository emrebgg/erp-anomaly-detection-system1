import { api, type RequestOptions } from './client'
import type {
  AnalysisResult,
  BackupPreview,
  CaseFull,
  CaseInput,
  CaseList,
  CaseMeta,
  CaseStatus,
  ClientProfile,
  Coverage,
  Example,
  Health,
  ImportPreview,
  ModelStatus,
  ProcessOptions,
  RetrieveResult,
  ReviewRequest,
  SourceCard,
} from './types'

const op = '/api/operator'
const legal = '/api/procurement-legal'

export type ModuleId = 'tender' | 'contract' | 'payment' | 'budget'
const modulePath: Record<ModuleId, string> = {
  tender: `${op}/tenders`,
  contract: `${op}/contracts`,
  payment: `${op}/payments`,
  budget: `${op}/budgets`,
}

export type SaveHashes = {
  expected_tender_sha256: string | null
  expected_contract_sha256: string | null
  expected_payment_sha256: string | null
  expected_budget_sha256: string | null
  expected_model_rationales_sha256: string | null
  expected_rag_rationales_sha256: string | null
  expected_process_sha256: string | null
  expected_process_rag_sha256: string | null
}

export function hashesOf(r: AnalysisResult): SaveHashes {
  return {
    expected_tender_sha256: r.tender_review?.review_sha256 ?? null,
    expected_contract_sha256: r.contract_review?.review_sha256 ?? null,
    expected_payment_sha256: r.payment_review?.review_sha256 ?? null,
    expected_budget_sha256: r.budget_review?.review_sha256 ?? null,
    expected_model_rationales_sha256: r.model_rationales?.bundle_sha256 ?? null,
    expected_rag_rationales_sha256: r.rag_rationales?.bundle_sha256 ?? null,
    expected_process_sha256: r.process_review?.review_sha256 ?? null,
    expected_process_rag_sha256: r.process_rag_rationales?.bundle_sha256 ?? null,
  }
}

export const endpoints = {
  profile: (o?: RequestOptions) => api.get<ClientProfile>('/api/client-profile', o),
  health: (o?: RequestOptions) => api.get<Health>(`${op}/health`, o),
  modelStatus: (o?: RequestOptions) => api.get<ModelStatus>(`${op}/model-status`, o),
  coverage: () => api.get<Coverage>(`${op}/coverage`),
  stop: (instanceId: string) => api.post<{ stopping: boolean }>(`${op}/stop`, { preview_id: instanceId }),

  examples: () => api.get<{ items: Example[] }>(`${legal}/examples`),
  catalog: () => api.get<{ version: string; sources: SourceCard[]; verification?: Record<string, unknown> }>(`${legal}/catalog`),
  importPreview: (file: File, o?: RequestOptions) => api.upload<ImportPreview>(`${legal}/import-preview`, file, o),
  templateUrl: (kind: 'blank' | 'example') => `${legal}/templates/${kind}`,
  review: (body: ReviewRequest, o?: RequestOptions) => api.post<AnalysisResult>(`${legal}/review`, body, o),
  retrieve: (body: {
    query: string
    context: ReviewRequest['context']
    transaction_date: string
    operation: string
    limit: number
  }) => api.post<RetrieveResult>('/api/procurement-rag/retrieve', body),

  processExample: () =>
    api.get<{ target: ReviewRequest; options: ProcessOptions; synthetic?: boolean }>(`${op}/process-example`),
  processReview: (
    body: { session_id: string; expected_analysis_sha256: string; expected_process_sha256: string | null } & ProcessOptions,
    o?: RequestOptions,
  ) => api.post<AnalysisResult>(`${op}/process-review`, body, o),

  modelRationale: (
    body: {
      session_id: string
      expected_analysis_sha256: string
      expected_model_rationales_sha256: string | null
      section: 'main' | 'tender' | 'contract' | 'budget'
      finding_id: string
      argument_id: string
      execution_profile: 'standard' | 'memory_saver'
    },
    o?: RequestOptions,
  ) => api.post<AnalysisResult>(`${op}/model-rationales`, body, o),
  ragRationale: (
    body: {
      session_id: string
      expected_analysis_sha256: string
      expected_rag_rationales_sha256: string | null
      finding_id: string
      profile: 'standard' | 'memory_saver'
    },
    o?: RequestOptions,
  ) => api.post<AnalysisResult>(`${op}/rag-rationales`, body, o),
  processRagRationale: (
    body: {
      session_id: string
      expected_analysis_sha256: string
      expected_process_sha256: string
      expected_process_rag_sha256: string | null
      finding_id: string
      profile: 'standard' | 'memory_saver'
    },
    o?: RequestOptions,
  ) => api.post<AnalysisResult>(`${op}/process-rag-rationales`, body, o),

  module: {
    example: (m: ModuleId, kind?: string) =>
      api.get<any>(`${modulePath[m]}/example`, { query: kind ? { kind } : undefined }),
    exampleUrl: (m: ModuleId, kind?: string) => `${modulePath[m]}/example${kind ? `?kind=${kind}` : ''}`,
    source: (m: ModuleId) => api.get<any>(`${modulePath[m]}/source`),
    importPreview: (m: ModuleId, file: File) => api.upload<ImportPreview<any>>(`${modulePath[m]}/import-preview`, file),
    review: (m: ModuleId, body: unknown, o?: RequestOptions) => api.post<AnalysisResult>(`${modulePath[m]}/review`, body, o),
    budgetTemplateUrl: (kind: 'blank' | 'example') => `${op}/budgets/templates/${kind}`,
  },

  cases: {
    list: (q: { q?: string; status?: CaseStatus | ''; limit?: number; offset?: number } = {}, o?: RequestOptions) =>
      api.get<CaseList>(`${op}/cases`, { ...o, query: q }),
    save: (body: { session_id: string; expected_analysis_sha256: string; title: string; actor: string } & SaveHashes) =>
      api.post<{ case: CaseFull; created: boolean }>(`${op}/cases`, body),
    get: (id: string) => api.get<CaseFull>(`${op}/cases/${id}`),
    update: (
      id: string,
      body: { title: string; status: CaseStatus; notes: string; actor: string; expected_revision: number },
    ) => api.patch<CaseFull>(`${op}/cases/${id}`, body),
    remove: (id: string, revision: number) => api.del(`${op}/cases/${id}`, { query: { expected_revision: revision } }),
    input: (id: string) => api.get<CaseInput>(`${op}/cases/${id}/input`),
    reportUrl: (id: string) => `${op}/cases/${id}/report`,
  },

  backup: {
    download: () => api.blob(`${op}/backup`),
    preview: (file: File) => api.upload<BackupPreview>(`${op}/backup/preview`, file),
    restore: (preview_id: string) =>
      api.post<{ added: number; skipped: number; overwritten: number }>(`${op}/backup/restore`, { preview_id }),
  },
}

export type CaseMetaT = CaseMeta
