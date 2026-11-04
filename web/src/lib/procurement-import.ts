import { isCaseInput, PROCUREMENT_VERSION, type CaseInput } from '@/lib/procurement-legal'

export type ImportIssue = { sheet: string | null; row: number | null; field: string | null; message: string }
export type ImportPreview = { version: string; input: CaseInput; input_sha256: string; counts: Record<string, number>; warnings: ImportIssue[]; warning_count: number; persisted: false; llm_called: false }
export class ImportFailure extends Error {
  issues: ImportIssue[]
  constructor(message: string, issues: ImportIssue[] = []) { super(message); this.issues = issues }
}
const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v)
function isIssue(v: unknown): v is ImportIssue { return object(v) && typeof v.message === 'string' && (v.sheet === null || typeof v.sheet === 'string') && (v.field === null || typeof v.field === 'string') && (v.row === null || Number.isInteger(v.row)) }

export async function previewProcurementFile(file: File, signal: AbortSignal): Promise<ImportPreview> {
  if (file.size > 1024 * 1024) throw new ImportFailure('Dosya en fazla 1 MiB olabilir.')
  if (!/\.(json|xlsx)$/i.test(file.name)) throw new ImportFailure('Yalnız Excel (.xlsx) veya JSON dosyası yükleyin.')
  const body = new FormData(); body.append('file', file)
  const response = await fetch('/api/procurement-legal/import-preview', { method: 'POST', body, signal })
  const data: unknown = await response.json()
  if (!response.ok) {
    const detail = object(data) ? data.detail : null
    throw new ImportFailure(typeof detail === 'string' ? detail : object(detail) && typeof detail.message === 'string' ? detail.message : 'Dosya kontrol edilemedi.', object(detail) && Array.isArray(detail.issues) ? detail.issues.filter(isIssue) : [])
  }
  const tables = ['invoices', 'payments', 'orders', 'receipts', 'order_lines', 'invoice_lines', 'receipt_lines']
  if (!object(data) || data.version !== PROCUREMENT_VERSION || data.persisted !== false || data.llm_called !== false
    || !isCaseInput(data.input) || typeof data.input_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(data.input_sha256)
    || !object(data.counts) || !Array.isArray(data.warnings) || !data.warnings.every(isIssue) || !Number.isInteger(data.warning_count)) throw new ImportFailure('Aktarım önizlemesi doğrulanamadı.')
  if (Number(data.warning_count) < data.warnings.length || data.warnings.length > 60) throw new ImportFailure('Aktarım uyarıları doğrulanamadı.')
  const counts = data.counts, input = data.input as unknown as Record<string, unknown>
  if (!tables.every(t => Number.isInteger(counts[t]) && counts[t] === (Array.isArray(input[t]) ? input[t].length : 0))) throw new ImportFailure('Önizleme kayıt sayıları uyuşmuyor.')
  return data as unknown as ImportPreview
}
