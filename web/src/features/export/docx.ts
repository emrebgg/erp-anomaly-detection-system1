import type { ReportModel, TemplateId } from './model'
import { labelFor, requestItems, recordEntries } from './model'
import { findingStatus, legalState, tableLabel } from '@/lib/labels'
import { latestModelRationale, latestRag, rationaleText } from '@/lib/findings'
import { fmt } from '@/lib/format'

export async function renderDocx(m: ReportModel, template: TemplateId, sections: Set<string>): Promise<Blob> {
  const d = await import('docx')
  const {
    Document,
    Packer,
    Paragraph,
    TextRun,
    HeadingLevel,
    Table,
    TableRow,
    TableCell,
    WidthType,
    AlignmentType,
    BorderStyle,
    Footer,
    Header,
    PageNumber,
    ShadingType,
    PageBreak,
    ImageRun,
    PageOrientation,
  } = d

  const BRASS = '8A6A35'
  const MUTED = '62656C'
  const LINE = 'E3E0D8'
  const FONT = 'Calibri'

  const p = (text: string, o: Record<string, unknown> = {}) => new Paragraph({ children: [new TextRun({ text, font: FONT, ...o })], spacing: { after: 120 } })
  const eyebrow = (t: string) => new Paragraph({ children: [new TextRun({ text: t.toLocaleUpperCase('tr-TR'), bold: true, size: 15, color: MUTED, characterSpacing: 30, font: FONT })], spacing: { before: 160, after: 60 } })
  const bullet = (t: string) => new Paragraph({ children: [new TextRun({ text: t, font: FONT, size: 20 })], bullet: { level: 0 }, spacing: { after: 40 } })
  const h1 = (t: string, pageBreak = false) => new Paragraph({ text: t, heading: HeadingLevel.HEADING_1, pageBreakBefore: pageBreak, spacing: { before: 240, after: 160 } })
  const h2 = (t: string, pageBreak = false) => new Paragraph({ text: t, heading: HeadingLevel.HEADING_2, pageBreakBefore: pageBreak, spacing: { before: 280, after: 80 } })
  const border = { style: BorderStyle.SINGLE, size: 4, color: LINE }
  const borders = { top: border, bottom: border, left: { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' }, right: { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' } }
  const cell = (t: string, o: { header?: boolean; width?: number; bold?: boolean; color?: string } = {}) =>
    new TableCell({
      children: [new Paragraph({ children: [new TextRun({ text: t || '—', bold: o.header || o.bold, size: o.header ? 16 : 19, color: o.header ? MUTED : o.color, font: FONT })] })],
      shading: o.header ? { type: ShadingType.CLEAR, fill: 'F6F5F2', color: 'auto' } : undefined,
      width: o.width ? { size: o.width, type: WidthType.PERCENTAGE } : undefined,
      margins: { top: 60, bottom: 60, left: 100, right: 100 },
      borders,
    })
  const table = (head: string[], rows: string[][], widths?: number[]) =>
    new Table({
      width: { size: 100, type: WidthType.PERCENTAGE },
      rows: [
        new TableRow({ tableHeader: true, children: head.map((h, i) => cell(h, { header: true, width: widths?.[i] })) }),
        ...rows.map((r) => new TableRow({ children: r.map((c, i) => cell(c, { width: widths?.[i], bold: i === 0 && head.length === 2 })) })),
      ],
    })
  const kv = (rows: [string, string][]) =>
    new Table({
      width: { size: 100, type: WidthType.PERCENTAGE },
      rows: rows.map(([k, v]) => new TableRow({ children: [cell(k, { width: 32, color: MUTED }), cell(v, { width: 68 })] })),
    })

  const findingParas = (f: ReportModel['findings'][number], pageBreak: boolean) => {
    const out: (InstanceType<typeof Paragraph> | InstanceType<typeof Table>)[] = []
    const st = findingStatus[f.status]
    const ls = f.legalState ? legalState[f.legalState] : null
    out.push(h2(`${f.id} · ${f.title}`, pageBreak))
    out.push(
      new Paragraph({
        children: [
          new TextRun({ text: st?.label ?? labelFor.status(f.status), bold: true, color: BRASS, size: 17, font: FONT }),
          ...(ls ? [new TextRun({ text: `   ·   ${ls.label}`, bold: true, color: MUTED, size: 17, font: FONT })] : []),
        ],
        spacing: { after: 80 },
      }),
    )
    out.push(p(f.statement ?? f.observation, { size: 21 }))
    if (m.recordsOnly) return out
    if (f.facts.length) {
      out.push(eyebrow('Hesaplanan olgular'))
      out.push(table(['Olgu', 'Değer', 'İlgili kayıtlar'], f.facts.map((x) => [x.label, x.value, x.evidence_ids.join(', ')]), [45, 20, 35]))
    }
    if (f.arguments.length) {
      out.push(eyebrow('Mevzuat dayanağı'))
      for (const a of f.arguments) {
        const draft = latestModelRationale(m.result, f.section, f.id, a.id)
        const dt = draft?.mode === 'llm_draft' ? rationaleText(draft, a) : null
        out.push(
          new Paragraph({
            children: [
              new TextRun({ text: `${a.law} `, bold: true, font: FONT }),
              new TextRun({ text: `m.${a.article}`, bold: true, color: BRASS, font: FONT }),
              new TextRun({ text: `  —  ${legalState[a.state]?.label ?? a.state}`, color: MUTED, size: 18, font: FONT }),
            ],
            border: { left: { style: BorderStyle.SINGLE, size: 18, color: BRASS, space: 8 } },
            spacing: { before: 80, after: 40 },
          }),
        )
        if (a.norm_paraphrase) out.push(new Paragraph({ children: [new TextRun({ text: 'Hükmün koşulu: ', bold: true, size: 19, font: FONT }), new TextRun({ text: a.norm_paraphrase, size: 19, font: FONT })], indent: { left: 240 }, spacing: { after: 40 } }))
        if (a.rule_connection) out.push(new Paragraph({ children: [new TextRun({ text: 'İlgisi: ', bold: true, size: 19, font: FONT }), new TextRun({ text: a.rule_connection, size: 19, font: FONT })], indent: { left: 240 }, spacing: { after: 40 } }))
        if (a.conditional_application) out.push(new Paragraph({ children: [new TextRun({ text: 'Koşullu uygulama: ', bold: true, size: 19, font: FONT }), new TextRun({ text: a.conditional_application, size: 19, font: FONT })], indent: { left: 240 }, spacing: { after: 40 } }))
        if (a.url) out.push(new Paragraph({ children: [new TextRun({ text: a.url, color: BRASS, size: 16, font: FONT })], indent: { left: 240 }, spacing: { after: 60 } }))
        if (dt) out.push(new Paragraph({ children: [new TextRun({ text: 'Model gerekçe taslağı: ', bold: true, color: BRASS, size: 19, font: FONT }), new TextRun({ text: dt, italics: true, size: 19, font: FONT })], indent: { left: 240 }, spacing: { after: 80 } }))
      }
    } else if (f.unmappedReason) {
      out.push(eyebrow('Mevzuat'), p(f.unmappedReason, { color: MUTED, size: 19 }))
    }
    const rag = f.section === 'main' ? latestRag(m.result, f.id) : null
    const rt = rag?.status === 'llm_draft' ? rationaleText(rag) : null
    if (rt) out.push(eyebrow('RAG ile kaynaklı açıklama'), p(rt, { italics: true, size: 19 }))
    if (f.questions.length) out.push(eyebrow('İstenecek belgeler ve sorular'), ...f.questions.map((q) => bullet(q.text)))
    if (f.missing.length) out.push(eyebrow('Eksik bilgiler'), ...f.missing.map(bullet))
    if (f.counterpoints.length) out.push(eyebrow('Alternatif açıklamalar'), ...f.counterpoints.map((c) => bullet(c.text)))
    if (f.evidence.length) out.push(eyebrow('Kanıt kayıtları'), p(f.evidence.map((e) => `${tableLabel[e.table] ?? e.table} ${String(e.record.id ?? e.id)}`).join(' · '), { size: 17, color: MUTED }))
    return out
  }

  const children: (InstanceType<typeof Paragraph> | InstanceType<typeof Table>)[] = []
  const org = [m.identity.institution, m.identity.unit].filter(Boolean).join(' · ')

  let logo: InstanceType<typeof Paragraph> | null = null
  if (m.identity.logo?.startsWith('data:image/')) {
    try {
      const type = m.identity.logo.includes('image/png') ? 'png' : m.identity.logo.includes('image/jpeg') ? 'jpg' : null
      if (type) {
        const bin = atob(m.identity.logo.split(',')[1])
        const data = Uint8Array.from(bin, (c) => c.charCodeAt(0))
        logo = new Paragraph({ children: [new ImageRun({ type, data, transformation: { width: 140, height: 56 } } as any)], spacing: { after: 240 } })
      }
    } catch {
      logo = null
    }
  }

  if (!m.recordsOnly && (template === 'full' || template === 'summary')) {
    if (logo) children.push(logo)
    children.push(eyebrow(org || 'Cerno · Satın alma incelemesi'))
    children.push(new Paragraph({ children: [new TextRun({ text: m.title, size: 56, font: 'Georgia' })], spacing: { after: 80 } }))
    children.push(new Paragraph({ children: [new TextRun({ text: template === 'full' ? 'İnceleme raporu' : 'Yönetici özeti', color: BRASS, size: 24, font: FONT })], border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: BRASS, space: 6 } }, spacing: { after: 240 } }))
    children.push(
      kv([
        ['İnceleme alanı', m.moduleTitle],
        ['Hazırlayan', m.identity.preparer || '—'],
        ['Rapor tarihi', fmt.dateLong(m.generatedAt)],
        ...(m.status ? ([['Takip durumu', m.status]] as [string, string][]) : []),
      ]),
    )
    children.push(eyebrow('Özet'))
    children.push(table(m.stats.map((s) => s.label), [m.stats.map((s) => s.value)]))
  }

  if (m.recordsOnly) {
    children.push(h1(m.title), h2('Yalnız kaynak kayıtları'),
      p('Otomatik bulgular, hesaplanan sonuçlar ve model açıklamaları bu belgede yer almaz.'),
      table(['Alan', 'Kaynak değeri'], recordEntries(m.input), [40, 60]))
  } else if (template === 'full') {
    children.push(h1('İçindekiler', true))
    m.findings.forEach((f, i) => children.push(p(`${i + 1}.  ${f.id} · ${f.title}`, { size: 20 })))
    if (sections.has('context')) children.push(h1('Kapsam ve bağlam', true), kv(m.context))
    if (sections.has('summary')) children.push(h1('Çalışan kontroller'), table(['Kontrol', 'Durum', 'Ayrıntı'], m.checks.map((c) => [c.title, findingStatus[c.status]?.label ?? c.status, c.detail]), [40, 18, 42]))
    if (sections.has('findings')) {
      children.push(h1('Bulgular', true))
      if (!m.findings.length) children.push(p('Seçili kontrollerde inceleme adayı oluşmadı.', { color: MUTED }))
      m.findings.forEach((f) => children.push(...findingParas(f, false)))
    }
    if (sections.has('findings') && m.result.process_review) {
      const process = m.result.process_review
      children.push(h1('Süreç ve ML incelemesi', true), p(`${process.processes.length} süreç · ${process.findings.length} süreç bulgusu`))
      for (const finding of process.findings) {
        const attempt = latestRag(m.result, finding.id, true)
        const text = attempt?.status === 'llm_draft' ? rationaleText(attempt) : null
        children.push(p(finding.title, { bold: true }), p(`${finding.process_id} · ${findingStatus[finding.status]?.label ?? finding.status}`, { color: MUTED }))
        if (text && !m.recordsOnly) children.push(p(text))
        if (attempt?.packet?.reasoning_mode === 'evidence_only') children.push(p('Yalnız süreç olguları açıklanır; hukuki dayanak eşleştirilmedi.', { color: MUTED }))
      }
    }
    if (sections.has('notes') && (m.notes || m.history?.length)) {
      children.push(h1('Notlar ve işlem geçmişi', true))
      if (m.notes) children.push(p(m.notes))
      if (m.history?.length) children.push(table(['Zaman', 'İşlem', 'Kişi'], m.history.map((h) => [fmt.dateTime(h.at), h.kind, h.actor])))
    }
    if (sections.has('sources') && m.sources.length) {
      children.push(h1('Ek · Kaynaklar', true), table(['Hüküm', 'Başlık', 'Doğrulama'], m.sources.map((s) => [`${s.law} m.${s.article}`, s.title, s.verified ?? '—']), [35, 45, 20]))
      children.push(eyebrow('Bütünlük'), kv(m.hashes))
    }
  } else if (template === 'summary') {
    children.push(eyebrow('Öne çıkan bulgular'))
    for (const f of m.findings.slice(0, 5)) {
      children.push(
        new Paragraph({
          children: [new TextRun({ text: `${f.title}`, bold: true, font: FONT }), new TextRun({ text: `  ${f.legalState ? legalState[f.legalState]?.label ?? '' : ''}`, color: BRASS, size: 17, font: FONT })],
          border: { left: { style: BorderStyle.SINGLE, size: 18, color: BRASS, space: 8 } },
          spacing: { before: 100, after: 30 },
        }),
        new Paragraph({ children: [new TextRun({ text: f.statement ?? f.observation, size: 19, font: FONT })], indent: { left: 240 }, spacing: { after: 80 } }),
      )
    }
    const qs = [...new Set(m.findings.flatMap((f) => f.questions.map((q) => q.text)))].slice(0, 8)
    if (qs.length) children.push(eyebrow('Açık sorular'), ...qs.map(bullet))
  } else if (template === 'request') {
    const groups = requestItems(m)
    if (logo) children.push(logo)
    children.push(
      new Paragraph({ children: [new TextRun({ text: org || 'T.C.', bold: true, font: FONT })], alignment: AlignmentType.CENTER }),
      new Paragraph({ children: [new TextRun({ text: m.identity.unit ? '' : '……………………………………', font: FONT })], alignment: AlignmentType.CENTER, spacing: { after: 240 } }),
      new Paragraph({ children: [new TextRun({ text: 'Sayı\t: ', font: FONT }), new TextRun({ text: '……………………', font: FONT }), new TextRun({ text: `\t\t\t\t\t${fmt.dateLong(m.generatedAt)}`, font: FONT })] }),
      new Paragraph({ children: [new TextRun({ text: 'Konu\t: İnceleme kapsamında belge talebi', font: FONT })], spacing: { after: 360 } }),
      new Paragraph({ children: [new TextRun({ text: '………………………………………… BİRİMİNE', bold: true, font: FONT })], alignment: AlignmentType.CENTER, spacing: { after: 360 } }),
      new Paragraph({
        children: [
          new TextRun({
            text: `“${m.title}” başlıklı ön inceleme kapsamında, aşağıda kayıt kimlikleriyle belirtilen işlemlere ilişkin belge ve açıklamaların, incelemenin tamamlanabilmesi için en geç ……/……/…… tarihine kadar tarafımıza iletilmesini rica ederim. Talep edilen belgeler, işlemlerin değerlendirilmesine yöneliktir; bu yazı herhangi bir aykırılık tespiti içermemektedir.`,
            font: FONT,
          }),
        ],
        alignment: AlignmentType.JUSTIFIED,
        indent: { firstLine: 720 },
        spacing: { after: 240, line: 320 },
      }),
    )
    groups.forEach((g, i) => {
      children.push(new Paragraph({ children: [new TextRun({ text: `${i + 1}. ${g.finding.title}`, bold: true, font: FONT })], spacing: { before: 160, after: 40 } }))
      children.push(new Paragraph({ children: [new TextRun({ text: `İlgili kayıtlar: ${g.records.join(', ') || '—'}`, size: 18, color: MUTED, font: FONT })], spacing: { after: 40 } }))
      g.items.forEach((t) => children.push(bullet(t)))
    })
    if (!groups.length) children.push(p('Bu incelemede ek belge talebi gerektiren bulgu bulunmamaktadır.', { italics: true }))
    children.push(
      new Paragraph({ children: [new TextRun({ text: 'Gereğini bilgilerinize rica ederim.', font: FONT })], indent: { firstLine: 720 }, spacing: { before: 360, after: 720 } }),
      new Paragraph({ children: [new TextRun({ text: m.identity.preparer || '……………………………', font: FONT })], alignment: AlignmentType.RIGHT }),
      new Paragraph({ children: [new TextRun({ text: 'İmza', color: MUTED, font: FONT })], alignment: AlignmentType.RIGHT }),
    )
  } else {
    m.findings.forEach((f, i) => children.push(...findingParas(f, i > 0)))
  }

  if (!m.recordsOnly && template !== 'request') children.push(new Paragraph({ children: [new PageBreak()] }), p(m.disclaimer, { italics: true, color: MUTED, size: 17 }))

  const doc = new Document({
    creator: m.identity.preparer || 'Cerno',
    title: m.title,
    description: m.moduleTitle,
    styles: {
      default: { document: { run: { font: FONT, size: 21, color: '121316' }, paragraph: { spacing: { line: 288 } } } },
      paragraphStyles: [
        { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: 'Georgia', size: 36, color: '121316' }, paragraph: { spacing: { before: 240, after: 160 } } },
        { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: FONT, size: 24, bold: true, color: '121316' }, paragraph: { spacing: { before: 280, after: 80 } } },
      ],
    },
    sections: [
      {
        properties: {
          page: {
            size: { orientation: m.identity.paper === 'landscape' ? PageOrientation.LANDSCAPE : PageOrientation.PORTRAIT },
            margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 },
          },
        },
        headers: template === 'request' ? undefined : { default: new Header({ children: [new Paragraph({ children: [new TextRun({ text: `${m.title}  ·  ${m.moduleTitle}`, size: 15, color: MUTED, font: FONT })], alignment: AlignmentType.RIGHT })] }) },
        footers: {
          default: new Footer({
            children: [
              new Paragraph({
                alignment: AlignmentType.RIGHT,
                children: [
                  ...(template === 'request' ? [] : [new TextRun({ text: m.recordsOnly ? 'Yalnız kaynak kayıtları.   ' : 'İnceleme adayıdır; hukuki karar değildir.   ', size: 14, color: MUTED, font: FONT })]),
                  new TextRun({ children: ['Sayfa ', PageNumber.CURRENT, ' / ', PageNumber.TOTAL_PAGES], size: 15, color: MUTED, font: FONT }),
                ],
              }),
            ],
          }),
        },
        children,
      },
    ],
  })
  return Packer.toBlob(doc)
}
