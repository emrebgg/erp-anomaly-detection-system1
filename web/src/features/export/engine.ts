import { toast } from 'sonner'
import type { ModuleKey } from '@/lib/api/types'
import type { ExportTarget } from '@/stores/actions'
import { saveBlob, saveJson, saveText } from '@/lib/download'
import { toCsv } from '@/lib/tsv'
import { buildModel, fileBase, recordEntries, SECTIONS, type ExportFormat, type TemplateId } from './model'
import { findingsAsMarkdown } from './text'
import { legalLabel, statusLabel } from '@/lib/findings'

export interface ExportOptions {
  format: ExportFormat
  template: TemplateId
  sections?: string[]
  recordsOnly?: boolean
  only?: string[]
}

const SUFFIX: Record<TemplateId, string> = { full: 'rapor', summary: 'ozet', request: 'belge-talebi', cards: 'bulgu-kartlari' }

export async function runExport(target: ExportTarget, module: ModuleKey, o: ExportOptions) {
  const m = buildModel(target, module, { recordsOnly: o.recordsOnly, only: o.only })
  if (o.recordsOnly && m.input === undefined) throw new Error('Kaynak girdisi bulunamadı. Kayıt dosyasını yeniden açın.')
  const sections = new Set(o.sections ?? SECTIONS.map((s) => s.id))
  const base = fileBase(m, SUFFIX[o.template])
  switch (o.format) {
    case 'pdf': {
      const { renderPdf } = await import('./pdf')
      return saveBlob(await renderPdf(m, o.template, sections), `${base}.pdf`)
    }
    case 'docx': {
      const { renderDocx } = await import('./docx')
      return saveBlob(await renderDocx(m, o.template, sections), `${base}.docx`)
    }
    case 'xlsx': {
      const { renderXlsx } = await import('./xlsx')
      return saveBlob(await renderXlsx(m), `${fileBase(m, 'calisma-kitabi')}.xlsx`)
    }
    case 'csv':
      if (o.recordsOnly) return saveText(toCsv([['Alan', 'Kaynak değeri'], ...recordEntries(m.input)]), `${fileBase(m, 'kayitlar')}.csv`, 'text/csv;charset=utf-8')
      return saveText(
        toCsv([
          ['Bulgu', 'Başlık', 'Durum', 'Mevzuat durumu', 'Gözlem', 'Dayanak', 'İstenecek belgeler'],
          ...m.findings.map((f) => [
            f.id,
            f.title,
            statusLabel(f.status),
            legalLabel(f.legalState),
            f.statement ?? f.observation,
            f.arguments.map((a) => `${a.law} m.${a.article}`).join(' | '),
            f.questions.map((q) => q.text).join(' | '),
          ]),
        ]),
        `${fileBase(m, 'bulgular')}.csv`,
        'text/csv;charset=utf-8',
      )
    case 'json':
      return saveJson(o.recordsOnly ? { title: m.title, input: m.input } : { title: m.title, module, generated_at: m.generatedAt, result: target.result, input: m.input }, `${fileBase(m, 'inceleme')}.json`)
    case 'md':
      if (o.recordsOnly) return saveText(`# ${m.title}\n\nYalnız kaynak kayıtları\n\n\`\`\`json\n${JSON.stringify(m.input, null, 2)}\n\`\`\`\n`, `${fileBase(m, 'kayitlar')}.md`, 'text/markdown;charset=utf-8')
      return saveText(findingsAsMarkdown(m.title, m.findings), `${fileBase(m, 'bulgular')}.md`, 'text/markdown;charset=utf-8')
  }
}

const FORMAT_LABEL: Record<ExportFormat, string> = { pdf: 'PDF', docx: 'Word', xlsx: 'Excel', csv: 'CSV', json: 'JSON', md: 'Markdown' }

export async function quickExport(target: ExportTarget, module: ModuleKey, format: ExportFormat, template: TemplateId = 'full', only?: string[]) {
  const t = toast.loading(`${FORMAT_LABEL[format]} hazırlanıyor…`, { description: 'Belge bu bilgisayarda üretiliyor.' })
  try {
    await runExport(target, module, { format, template, only })
    toast.success(`${FORMAT_LABEL[format]} indirildi`, { id: t, description: undefined })
  } catch (e) {
    console.error(e)
    toast.error('Belge üretilemedi', { id: t, description: (e as Error)?.message })
  }
}

export async function exportTracker(format: 'xlsx' | 'pdf' | 'csv', rows: { id: string; title: string; status: string; notes: string; actor: string; created_at: string; updated_at: string; revision: number; origin: string }[], statusLabelOf: (s: string) => string) {
  const t = toast.loading('Takip çizelgesi hazırlanıyor…')
  const { fmt } = await import('@/lib/format')
  try {
    const name = `takip-cizelgesi-${fmt.today()}`
    if (format === 'xlsx') {
      const { renderTrackerXlsx } = await import('./xlsx')
      saveBlob(
        await renderTrackerXlsx(
          rows.map((r) => ({ ...r, status: statusLabelOf(r.status), created: fmt.dateTime(r.created_at), updated: fmt.dateTime(r.updated_at), origin: r.origin === 'backup' ? 'Yedek' : 'Yerel' })),
          'Takip çizelgesi',
        ),
        `${name}.xlsx`,
      )
    } else if (format === 'pdf') {
      const { renderTrackerPdf } = await import('./pdf')
      saveBlob(await renderTrackerPdf(rows.map((r) => ({ title: r.title, status: statusLabelOf(r.status), updated: fmt.dateTime(r.updated_at), actor: r.actor, notes: r.notes })), 'Kayıtlı incelemeler'), `${name}.pdf`)
    } else {
      saveText(toCsv([['Başlık', 'Durum', 'Notlar', 'Kaydeden', 'Son güncelleme', 'Kimlik'], ...rows.map((r) => [r.title, statusLabelOf(r.status), r.notes, r.actor, fmt.dateTime(r.updated_at), r.id])]), `${name}.csv`, 'text/csv;charset=utf-8')
    }
    toast.success('Takip çizelgesi indirildi', { id: t })
  } catch (e) {
    toast.error('Çizelge üretilemedi', { id: t, description: (e as Error)?.message })
  }
}
