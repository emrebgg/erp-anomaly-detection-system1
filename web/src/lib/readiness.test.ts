import { describe, expect, it } from 'vitest'
import { formatImportIssue } from './api/client'
import { emptyModule, hasUnsaved } from '@/stores/workspace'
import type { AnalysisResult } from './api/types'
import { latestModelRationale, latestRag, rationaleText } from './findings'
import { buildModel, inputTables } from '@/features/export/model'
import { MODULES } from './modules'
import { fmt } from './format'

describe('import warning display', () => {
  it('keeps the location and message from structured server warnings', () => {
    expect(
      formatImportIssue({
        sheet: 'invoices',
        row: 2,
        field: 'order_id',
        message: 'Bağlı kayıt bu aktarımda yok.',
      }),
    ).toBe('invoices · 2 · order_id: Bağlı kayıt bu aktarımda yok.')
    expect(formatImportIssue('Kapsam kontrol edilmeli.')).toBe('Kapsam kontrol edilmeli.')
  })
})

describe('source excerpt locations from the real API', () => {
  it('renders structured HTML and Word fragment locations without exposing objects', () => {
    expect(fmt.sourceLocator({ kind: 'html_text_fragment' })).toBe('HTML metin parçası')
    expect(fmt.sourceLocator({ kind: 'legacy_word_fragment', review: 'conversion metadata' })).toBe('Word metin parçası')
  })
  it('preserves actual PDF page and paragraph record numbers', () => {
    expect(fmt.sourceLocator({ kind: 'pdf_page_fragment', page: 6 })).toBe('PDF metin parçası · sayfa 6')
    expect(fmt.sourceLocator({ kind: 'paragraph', index: 455 })).toBe('Paragraf kaydı 455')
  })
  it('accepts legacy text and degrades unknown metadata to a readable label', () => {
    expect(fmt.sourceLocator('Bölüm 2')).toBe('Bölüm 2')
    expect(fmt.sourceLocator({ kind: 'other' })).toBe('Kaynak metin parçası')
    expect(fmt.sourceLocator(null)).toBeNull()
  })
})

describe('unsaved review protection', () => {
  it('protects records before the first analysis, including immediately after import', () => {
    const state = emptyModule()
    expect(hasUnsaved(state)).toBe(false)
    state.tables = { invoices: [{ id: 'F-1' }] }
    expect(state.dirty).toBe(false)
    expect(hasUnsaved(state)).toBe(true)
  })

  it('does not warn for an unchanged saved review but protects later changes', () => {
    const state = emptyModule()
    state.tables = { invoices: [{ id: 'F-1' }] }
    state.result = { review_session_id: 'session' } as AnalysisResult
    expect(hasUnsaved(state)).toBe(true)
    state.savedCaseId = 'saved'
    expect(hasUnsaved(state)).toBe(false)
    state.dirty = true
    expect(hasUnsaved(state)).toBe(true)
  })
})

describe('validated local-model explanations', () => {
  it('renders real draft fields and binds the reference to the selected provision', () => {
    const text = rationaleText({ mode: 'llm_draft', body: { case_summary: 'Kayıt farkı araştırılmalıdır.', rule_application: '[[DAYANAK]] koşulları incelenmelidir.', uncertainty: 'Asıl belge bekleniyor.' } }, { law: 'Seçili kanun', article: 'm.33' })
    expect(text).toContain('Seçili kanun · m.33 koşulları incelenmelidir.')
    expect(text).toContain('Asıl belge bekleniyor.')
    expect(text).not.toContain('case_summary')
    expect(text).not.toContain('[[DAYANAK]]')
  })

  it('renders RAG connections with the sources actually cited by the model', () => {
    const text = rationaleText({ status: 'llm_draft', output: { case_summary: 'Olgu özeti.', connections: [{ explanation: 'Koşullu inceleme gerekir.', source_ids: ['S1'] }] }, packet: { sources: [{ source_id: 'S1', law: 'Seçili kanun', article: 'm.33' }, { source_id: 'S2', law: 'Kullanılmayan kaynak' }] } })
    expect(text).toContain('Koşullu inceleme gerekir.')
    expect(text).toContain('Kaynaklar: Seçili kanun · m.33')
    expect(text).not.toContain('Kullanılmayan kaynak')
    expect(text).not.toContain('connections')
  })

  it('never presents rejected replies or transport metadata as explanation text', () => {
    expect(rationaleText({ status: 'rejected', response: { model: 'local', eval_count: 42 } })).toBeNull()
    expect(rationaleText({ mode: 'fallback', body: { case_summary: 'Reddedilen metin.' } })).toBeNull()
    expect(rationaleText({ response: { eval_count: 42 } })).toBeNull()
  })

  it('keeps an earlier accepted explanation visible after a later failed attempt', () => {
    const accepted = { section: 'main', finding_id: 'F1', argument_id: 'A1', mode: 'llm_draft' }
    const rag = { finding_id: 'F1', status: 'llm_draft' }
    const result = { model_rationales: { attempts: [accepted, { ...accepted, mode: 'fallback' }] }, rag_rationales: { attempts: [rag, { ...rag, status: 'rejected' }] } } as unknown as AnalysisResult
    expect(latestModelRationale(result, 'main', 'F1', 'A1')).toBe(accepted)
    expect(latestRag(result, 'F1')).toBe(rag)
  })
})

describe('saved module report records', () => {
  for (const module of ['tender', 'contract', 'payment', 'budget'] as const) {
    it(`exports the analyzed ${module} records when the envelope input is empty`, () => {
      const key = MODULES[module].reviewKey!
      const input = { context: emptyModule().context, records: [{ id: 'FIRST' }, { id: 'LAST' }] }
      const result = { context: input.context, [key]: { input, checks: [], entries: [] } } as unknown as AnalysisResult
      const report = buildModel({ kind: 'case', title: 'Saved review', result, input: { invoices: [] } }, module)
      expect(inputTables(report.input).flatMap(t => t.rows).map(r => r.id)).toEqual(['FIRST', 'LAST'])
    })
  }
  it('keeps nested record ownership in raw Excel tables', () => {
    const tables = inputTables({ contracts: [{ id: 'C1', increases: [{ id: 'I1' }] }, { id: 'C2', increases: [{ id: 'I2' }] }] })
    expect(tables.flatMap(t => t.rows).filter(r => r.üst_kayıt)).toEqual([{ üst_kayıt: 'C1', id: 'I1' }, { üst_kayıt: 'C2', id: 'I2' }])
  })
})
