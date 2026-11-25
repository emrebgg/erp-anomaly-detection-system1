import { api } from './client'
import type { LibraryFinding, PerformanceMetrics } from './library'

export interface ErrorCohort {
  field: string
  value: string
  tp: number
  fp: number
  tn: number
  fn: number
  positive_support: number
  negative_support: number
  precision: string | null
  recall: string | null
}
export interface ReviewEvidence {
  source_kind: string
  score_explanation?: {
    method: string
    base_value: string
    raw_score: string
    contributions: { feature: string; value: unknown; contribution: string }[]
    causal: false
    source_url: string
  }
  id: string
  dataset_id: string
  dataset_name: string
  case_id: string
  analysis_sha256: string
  outcome: string
  source_label: boolean | null
  predicted: boolean | null
  findings: LibraryFinding[]
  source_records: unknown[]
  source_record_count: number
  source_records_truncated: boolean
  active_match: boolean
  rag: {
    state: string
    reason?: string
    matches: {
      source_id: string
      law?: string
      article?: string
      source_url?: string
      excerpt?: { text: string; verified?: boolean }
    }[]
  }
  llm: {
    state: string
    model: string | null
    draft_text: string
    explanation_sha256: string | null
    semantic_accuracy: null
    legal_accuracy: null
  }
  automated_checks: Record<string, boolean>
}
export interface ResearchEvidence {
  version: string
  error_analysis: {
    datasets: {
      id: string
      name: string
      kind: string
      metrics: PerformanceMetrics
      cohorts: ErrorCohort[]
      limitations: string[]
    }[]
  }
  targeted_validation: {
    records: number
    positive_support: number
    models: Record<string, PerformanceMetrics>
    scope: string
    freeze_sha256: string
    feature_scope: Record<string, string>
    networks: {
      seed: number
      records: number
      metrics: Record<string, PerformanceMetrics>
      topologies: {
        type: string
        support: number
        models: Record<string, { tp: number; fn: number; recall: string }>
      }[]
    }[]
  }
  review_queue: ReviewEvidence[]
  showcase: { steps: string[]; case_ids: string[] }
  limitations: string[]
  additional_sources: { name: string; url: string; decision: string; records?: number; license?: string }[]
}
export const researchApi = {
  evidence: (signal?: AbortSignal) =>
    api.get<ResearchEvidence>('/api/operator/dataset-library/research', { signal }),
}
