import type { Content, TDocumentDefinitions } from 'pdfmake/interfaces'
import manrope400 from '@expo-google-fonts/manrope/400Regular/Manrope_400Regular.ttf?url'
import manrope600 from '@expo-google-fonts/manrope/600SemiBold/Manrope_600SemiBold.ttf?url'
import manrope700 from '@expo-google-fonts/manrope/700Bold/Manrope_700Bold.ttf?url'
import serif400 from '@expo-google-fonts/instrument-serif/400Regular/InstrumentSerif_400Regular.ttf?url'
import serifItalic from '@expo-google-fonts/instrument-serif/400Regular_Italic/InstrumentSerif_400Regular_Italic.ttf?url'
import type { ReportModel, TemplateId } from './model'
import { labelFor, requestItems, recordEntries } from './model'
import { legalState, findingStatus, tableLabel } from '@/lib/labels'
import { latestModelRationale, latestRag, rationaleText } from '@/lib/findings'
import { fmt } from '@/lib/format'

const C = { ink: '#121316', ink2: '#3A3C41', muted: '#62656C', line: '#E3E0D8', soft: '#F6F5F2', brass: '#8A6A35', brassSoft: '#F3ECDF', critical: '#B42318', serious: '#B54708', warning: '#8A6100', good: '#1D7A4B' }
export const NO_LIGATURES = { calt: false, liga: false, dlig: false }
const TONE: Record<string, string> = { critical: C.critical, serious: C.serious, warning: C.warning, good: C.good, info: '#2C5A88', neutral: C.muted, brass: C.brass }

async function b64(url: string) {
  const buf = await (await fetch(url)).arrayBuffer()
  let s = ''
  const bytes = new Uint8Array(buf)
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  return btoa(s)
}

let ready: Promise<any> | null = null
export async function pdfMake() {
  ready ??= (async () => {
    const mod: any = await import('pdfmake/build/pdfmake')
    const pm = mod.default ?? mod
    const [r, s, b, d, di] = await Promise.all([b64(manrope400), b64(manrope600), b64(manrope700), b64(serif400), b64(serifItalic)])
    pm.addVirtualFileSystem({ 'm4.ttf': r, 'm6.ttf': s, 'm7.ttf': b, 's4.ttf': d, 's4i.ttf': di })
    pm.setFonts({
      Manrope: { normal: 'm4.ttf', bold: 'm7.ttf', italics: 'm4.ttf', bolditalics: 'm7.ttf' },
      ManropeSemi: { normal: 'm6.ttf', bold: 'm7.ttf', italics: 'm6.ttf', bolditalics: 'm7.ttf' },
      Serif: { normal: 's4.ttf', bold: 's4.ttf', italics: 's4i.ttf', bolditalics: 's4i.ttf' },
    })
    return pm
  })()
  return ready
}

const eyebrow = (t: string): Content => ({ text: t.toLocaleUpperCase('tr-TR'), fontSize: 7, bold: true, color: C.muted, characterSpacing: 1.4, margin: [0, 0, 0, 4] })
const rule = (w = 515, color = C.brass): Content => ({ canvas: [{ type: 'line', x1: 0, y1: 0, x2: w, y2: 0, lineWidth: 0.8, lineColor: color }], margin: [0, 6, 0, 10] })
const pill = (t: string, tone: string): Content => ({ text: ` ${t} `, fontSize: 7.5, bold: true, color: TONE[tone] ?? C.muted })

function tableLayout() {
  return {
    hLineWidth: (i: number) => (i === 0 ? 0 : 0.5),
    vLineWidth: () => 0,
    hLineColor: () => C.line,
    paddingTop: () => 5,
    paddingBottom: () => 5,
    paddingLeft: () => 6,
    paddingRight: () => 6,
    fillColor: (i: number) => (i === 0 ? C.soft : null),
  }
}

function kvTable(rows: [string, string][], widths: any = [150, '*']): Content {
  return {
    table: { widths, body: rows.map(([k, v]) => [{ text: k, color: C.muted, fontSize: 8.5 }, { text: v || '—', fontSize: 9 }]) },
    layout: { ...tableLayout(), fillColor: () => null },
    margin: [0, 0, 0, 12],
  }
}

function findingBlock(m: ReportModel, f: ReportModel['findings'][number], i: number, cards: boolean): Content[] {
  const st = findingStatus[f.status]
  const ls = f.legalState ? legalState[f.legalState] : null
  const out: Content[] = [{
    unbreakable: true,
    pageBreak: cards && i > 0 ? 'before' : undefined,
    stack: [{
      text: `${f.id} · ${f.title}`,
      style: 'h2',
      tocItem: !cards,
      id: `f-${i}`,
    } as Content,
    { text: [pill(st?.label ?? labelFor.status(f.status), st?.tone ?? 'neutral'), ls ? '   ' : '', ls ? pill(ls.label, ls.tone) : ''] as any, margin: [0, 0, 0, 6] },
    { text: f.statement ?? f.observation, margin: [0, 0, 0, 8], lineHeight: 1.35 }],
  }]
  if (m.recordsOnly) return out
  if (f.facts.length)
    out.push(eyebrow('Hesaplanan olgular'), {
      table: {
        headerRows: 1,
        widths: ['*', 'auto', 150],
        body: [
          [{ text: 'Olgu', style: 'th' }, { text: 'Değer', style: 'th' }, { text: 'İlgili kayıtlar', style: 'th' }],
          ...f.facts.map((x) => [x.label, { text: x.value, bold: true }, { text: x.evidence_ids.join(', '), fontSize: 7.5, color: C.muted }]),
        ],
      },
      layout: tableLayout(),
      margin: [0, 0, 0, 10],
    })
  if (f.arguments.length) {
    out.push(eyebrow('Mevzuat dayanağı'))
    for (const a of f.arguments) {
      const lsA = legalState[a.state]
      const draft = latestModelRationale(m.result, f.section, f.id, a.id)
      const draftText = draft?.mode === 'llm_draft' ? rationaleText(draft, a) : null
      out.push({
        table: {
          widths: ['*'],
          body: [
            [
              {
                stack: [
                  { text: [{ text: `${a.law} `, bold: true }, { text: `m.${a.article}`, color: C.brass, bold: true }] },
                  lsA ? { text: lsA.label, fontSize: 7.5, color: TONE[lsA.tone], bold: true, margin: [0, 2, 0, 4] } : '',
                  a.norm_paraphrase ? { text: [{ text: 'Hükmün koşulu: ', bold: true }, a.norm_paraphrase], fontSize: 8.5, margin: [0, 2, 0, 2] } : '',
                  a.rule_connection ? { text: [{ text: 'İlgisi: ', bold: true }, a.rule_connection], fontSize: 8.5, margin: [0, 2, 0, 2] } : '',
                  a.conditional_application ? { text: [{ text: 'Koşullu uygulama: ', bold: true }, a.conditional_application], fontSize: 8.5, margin: [0, 2, 0, 2] } : '',
                  a.url ? { text: a.url, link: a.url, fontSize: 7, color: C.brass, margin: [0, 2, 0, 0] } : '',
                  draftText ? { text: [{ text: 'Model gerekçe taslağı: ', bold: true, color: C.brass }, draftText], fontSize: 8.5, margin: [0, 4, 0, 0], italics: true } : '',
                ],
              },
            ],
          ],
        },
        layout: { hLineWidth: () => 0.5, vLineWidth: (i: number) => (i === 0 ? 2 : 0), vLineColor: () => C.brass, hLineColor: () => C.line, paddingLeft: () => 10, paddingTop: () => 6, paddingBottom: () => 6 },
        margin: [0, 0, 0, 6],
      })
    }
  } else if (f.unmappedReason) out.push(eyebrow('Mevzuat'), { text: f.unmappedReason, color: C.muted, fontSize: 8.5, margin: [0, 0, 0, 8] })
  const rag = f.section === 'main' ? latestRag(m.result, f.id) : null
  const ragText = rag?.status === 'llm_draft' ? rationaleText(rag) : null
  if (ragText) out.push(eyebrow('RAG ile kaynaklı açıklama'), { text: ragText, fontSize: 8.5, italics: true, margin: [0, 0, 0, 8] })
  if (f.questions.length) out.push(eyebrow('İstenecek belgeler ve sorular'), { ul: f.questions.map((q) => q.text), fontSize: 8.5, margin: [0, 0, 0, 8] })
  if (f.missing.length) out.push(eyebrow('Eksik bilgiler'), { ul: f.missing, fontSize: 8.5, margin: [0, 0, 0, 8] })
  if (f.counterpoints.length) out.push(eyebrow('Alternatif açıklamalar'), { ul: f.counterpoints.map((c) => c.text), fontSize: 8.5, color: C.muted, margin: [0, 0, 0, 8] })
  if (f.evidence.length)
    out.push(eyebrow('Kanıt kayıtları'), {
      text: f.evidence.map((e) => `${tableLabel[e.table] ?? e.table} ${String(e.record.id ?? e.id)}`).join(' · '),
      fontSize: 7.5,
      color: C.muted,
      margin: [0, 0, 0, 14],
    })
  return out
}

function cover(m: ReportModel, subtitle: string): Content[] {
  return [
    m.identity.logo ? { image: m.identity.logo, fit: [120, 48], margin: [0, 0, 0, 24] } : { text: '' },
    eyebrow([m.identity.institution, m.identity.unit].filter(Boolean).join(' · ') || 'Cerno · Satın alma incelemesi'),
    { text: m.title, style: 'display', margin: [0, 6, 0, 4] },
    { text: subtitle, color: C.brass, fontSize: 11, margin: [0, 0, 0, 0] },
    rule(),
    kvTable(
      [
        ['İnceleme alanı', m.moduleTitle],
        ['Hazırlayan', m.identity.preparer || '—'],
        ['Rapor tarihi', fmt.dateLong(m.generatedAt)],
        ...(m.status ? ([['Takip durumu', m.status]] as [string, string][]) : []),
        ...(m.caseId ? ([['Kayıt kimliği', m.caseId]] as [string, string][]) : []),
      ],
      [110, '*'],
    ),
    {
      columns: m.stats.map((s) => ({ stack: [{ text: s.value, fontSize: 22, bold: true }, { text: s.label, fontSize: 7.5, color: C.muted }] })),
      margin: [0, 10, 0, 18],
    },
    { text: m.disclaimer, fontSize: 8, color: C.muted, italics: true },
  ]
}

export async function renderPdf(m: ReportModel, template: TemplateId, sections: Set<string>): Promise<Blob> {
  // pdfmake replaces list entries with layout nodes. Keep API/cache arrays intact.
  m = structuredClone(m)
  const pm = await pdfMake()
  const content: Content[] = []
  if (m.recordsOnly) {
    content.push({ text: m.title, style: 'display' }, { text: 'Yalnız kaynak kayıtları', style: 'h1' },
      { text: 'Otomatik bulgular, hesaplanan sonuçlar ve model açıklamaları bu belgede yer almaz.', margin: [0, 0, 0, 12] },
      { table: { headerRows: 1, widths: [190, '*'], body: [[{ text: 'Alan', style: 'th' }, { text: 'Kaynak değeri', style: 'th' }], ...recordEntries(m.input)] }, layout: tableLayout(), fontSize: 8 })
  } else if (template === 'full') {
    content.push(...cover(m, 'İnceleme raporu'))
    content.push({ toc: { title: { text: 'İçindekiler', style: 'h1' } }, pageBreak: 'before' } as Content)
    if (sections.has('context')) content.push({ text: 'Kapsam ve bağlam', style: 'h1', tocItem: true, pageBreak: 'before' } as Content, kvTable(m.context))
    if (sections.has('summary')) {
      content.push({ text: 'Çalışan kontroller', style: 'h1', tocItem: true } as Content, {
        table: {
          headerRows: 1,
          widths: ['*', 90, '*'],
          body: [
            [{ text: 'Kontrol', style: 'th' }, { text: 'Durum', style: 'th' }, { text: 'Ayrıntı', style: 'th' }],
            ...m.checks.map((c) => [c.title, { text: findingStatus[c.status]?.label ?? c.status, color: TONE[findingStatus[c.status]?.tone ?? 'neutral'], bold: true, fontSize: 8 }, { text: c.detail, fontSize: 8, color: C.muted }]),
          ],
        },
        layout: tableLayout(),
      })
    }
    if (sections.has('findings')) {
      content.push({ text: 'Bulgular', style: 'h1', tocItem: true, pageBreak: 'before' } as Content)
      if (!m.findings.length) content.push({ text: 'Seçili kontrollerde inceleme adayı oluşmadı.', color: C.muted })
      m.findings.forEach((f, i) => content.push(...findingBlock(m, f, i, false)))
    }
    if (sections.has('findings') && m.result.process_review) {
      const process = m.result.process_review
      content.push({ text: 'Süreç ve ML incelemesi', style: 'h1', tocItem: true, pageBreak: 'before' } as Content,
        { text: `${process.processes.length} süreç · ${process.findings.length} süreç bulgusu`, margin: [0, 0, 0, 10] })
      for (const finding of process.findings) {
        const attempt = latestRag(m.result, finding.id, true)
        const text = attempt?.status === 'llm_draft' ? rationaleText(attempt) : null
        content.push({ unbreakable: true, stack: [
          { text: finding.title, style: 'h2' },
          { text: `${finding.process_id} · ${findingStatus[finding.status]?.label ?? finding.status}`, color: C.muted, fontSize: 8 },
          ...(text && !m.recordsOnly ? [{ text, margin: [0, 5, 0, 10] } as Content] : []),
          ...(attempt?.packet?.reasoning_mode === 'evidence_only' ? [{ text: 'Yalnız süreç olguları açıklanır; hukuki dayanak eşleştirilmedi.', color: C.muted, fontSize: 8 } as Content] : []),
        ] })
      }
    }
    if (sections.has('notes') && (m.notes || m.history?.length)) {
      content.push({ text: 'Notlar ve işlem geçmişi', style: 'h1', tocItem: true, pageBreak: 'before' } as Content)
      if (m.notes) content.push({ text: m.notes, margin: [0, 0, 0, 10] })
      if (m.history?.length) content.push(kvTable(m.history.map((h) => [fmt.dateTime(h.at), `${h.kind} · ${h.actor}`])))
    }
    if (sections.has('sources') && m.sources.length) {
      content.push({ text: 'Ek · Kaynaklar', style: 'h1', tocItem: true, pageBreak: 'before' } as Content, {
        table: {
          headerRows: 1,
          widths: [80, '*', 70],
          body: [
            [{ text: 'Kaynak', style: 'th' }, { text: 'Hüküm', style: 'th' }, { text: 'Doğrulama', style: 'th' }],
            ...m.sources.map((s) => [{ text: s.id, fontSize: 7 }, { stack: [{ text: `${s.law} m.${s.article}`, bold: true, fontSize: 8.5 }, { text: s.title, fontSize: 8, color: C.muted }, s.url ? { text: s.url, link: s.url, fontSize: 6.5, color: C.brass } : ''] }, { text: s.verified ?? '—', fontSize: 7.5 }]),
          ],
        },
        layout: tableLayout(),
      })
      content.push(eyebrow('Bütünlük'), kvTable(m.hashes.map(([k, v]) => [k, v])))
    }
  } else if (template === 'summary') {
    content.push(
      eyebrow([m.identity.institution, m.identity.unit].filter(Boolean).join(' · ') || 'Yönetici özeti'),
      { text: m.title, style: 'display', fontSize: 26 },
      { text: `${m.moduleTitle} · ${fmt.dateLong(m.generatedAt)}`, color: C.brass, margin: [0, 2, 0, 0] },
      rule(),
      { columns: m.stats.map((s) => ({ stack: [{ text: s.value, fontSize: 20, bold: true }, { text: s.label, fontSize: 7.5, color: C.muted }] })), margin: [0, 0, 0, 14] },
      eyebrow('Öne çıkan bulgular'),
      ...m.findings.slice(0, 5).map((f) => ({
        table: { widths: ['*'], body: [[{ stack: [{ text: [{ text: `${f.id} `, color: C.muted, fontSize: 7.5 }, { text: f.title, bold: true }] }, { text: f.statement ?? f.observation, fontSize: 8.5, color: C.ink2, margin: [0, 2, 0, 0] }, f.legalState ? { text: legalState[f.legalState]?.label ?? '', fontSize: 7.5, bold: true, color: TONE[legalState[f.legalState]?.tone ?? 'neutral'], margin: [0, 3, 0, 0] } : ''] }]] },
        layout: { hLineWidth: () => 0, vLineWidth: (i: number) => (i === 0 ? 2 : 0), vLineColor: () => C.brass, paddingLeft: () => 10, paddingTop: () => 4, paddingBottom: () => 4 },
        margin: [0, 0, 0, 6],
      }) as Content),
      ...(m.findings.length > 5 ? [{ text: `+${m.findings.length - 5} bulgu daha · tam raporda`, fontSize: 8, color: C.muted, margin: [0, 0, 0, 10] } as Content] : []),
      eyebrow('Açık sorular'),
      { ul: [...new Set(m.findings.flatMap((f) => f.questions.map((q) => q.text)))].slice(0, 8), fontSize: 8.5, margin: [0, 0, 0, 12] },
      { text: m.disclaimer, fontSize: 7.5, color: C.muted, italics: true },
    )
  } else if (template === 'request') {
    const groups = requestItems(m)
    content.push(
      { columns: [{ text: [m.identity.institution, m.identity.unit].filter(Boolean).join('\n') || 'T.C.\n……………………………', bold: true }, { text: fmt.dateLong(m.generatedAt), alignment: 'right' }] },
      { text: '\nSayı : ……………………\nKonu : İnceleme kapsamında belge talebi\n\n', fontSize: 9.5 },
      { text: '……………………………………… BİRİMİNE\n\n', bold: true, alignment: 'center' },
      { text: `“${m.title}” başlıklı ön inceleme kapsamında, aşağıda kayıt kimlikleriyle belirtilen işlemlere ilişkin belge ve açıklamaların incelemenin tamamlanabilmesi için tarafımıza iletilmesini rica ederim. Talep edilen belgeler, işlemlerin değerlendirilmesine yöneliktir; bu yazı herhangi bir aykırılık tespiti içermemektedir.\n\n`, lineHeight: 1.4, alignment: 'justify' },
      ...groups.flatMap((g, i) => [
        { text: `${i + 1}. ${g.finding.title}`, bold: true, margin: [0, 6, 0, 2] } as Content,
        { text: `İlgili kayıtlar: ${g.records.join(', ') || '—'}`, fontSize: 8, color: C.muted, margin: [0, 0, 0, 2] } as Content,
        { ul: g.items, margin: [0, 0, 0, 4] } as Content,
      ]),
      ...(groups.length ? [] : [{ text: 'Bu incelemede ek belge talebi gerektiren bulgu bulunmamaktadır.', italics: true } as Content]),
      { text: '\nGereğini bilgilerinize rica ederim.\n\n\n', lineHeight: 1.4 },
      { text: [m.identity.preparer || '……………………………', '\n', 'İmza'], alignment: 'right' },
    )
  } else {
    m.findings.forEach((f, i) => content.push(...findingBlock(m, f, i, true)))
    if (!m.findings.length) content.push({ text: 'Bulgu yok.', color: C.muted })
  }

  const doc: TDocumentDefinitions = {
    pageSize: 'A4',
    pageOrientation: m.identity.paper,
    pageMargins: [48, 58, 48, 54],
    info: { title: m.title, subject: m.moduleTitle, creator: 'Cerno' },
    header: (page: number) =>
      page === 1 && template !== 'cards'
        ? null
        : { columns: [{ text: m.title, fontSize: 7, color: C.muted }, { text: m.moduleTitle, fontSize: 7, color: C.brass, alignment: 'right' }], margin: [48, 24, 48, 0] },
    footer: (page: number, count: number) => ({
      columns: [{ text: m.recordsOnly ? 'Yalnız kaynak kayıtları · otomatik sonuç içermez.' : 'İnceleme adayıdır; hukuki karar değildir.', fontSize: 6.5, color: C.muted }, { text: `${page} / ${count}`, fontSize: 7, color: C.muted, alignment: 'right' }],
      margin: [48, 18, 48, 0],
    }),
    content,
    defaultStyle: { font: 'Manrope', fontSize: 9.5, color: C.ink, lineHeight: 1.25, fontFeatures: NO_LIGATURES } as any,
    styles: {
      display: { font: 'Serif', fontSize: 34, lineHeight: 1 },
      h1: { font: 'Serif', fontSize: 20, margin: [0, 0, 0, 10] },
      h2: { font: 'ManropeSemi', fontSize: 11.5, bold: true, margin: [0, 10, 0, 4] },
      th: { fontSize: 7, bold: true, color: C.muted, characterSpacing: 0.6 },
    },
  }
  return pm.createPdf(doc).getBlob()
}

export async function renderTrackerPdf(rows: { title: string; status: string; updated: string; actor: string; notes: string }[], title: string): Promise<Blob> {
  const pm = await pdfMake()
  return pm
    .createPdf({
      pageSize: 'A4',
      pageOrientation: 'landscape',
      pageMargins: [40, 48, 40, 44],
      content: [
        eyebrow('Takip çizelgesi'),
        { text: title, font: 'Serif', fontSize: 24 },
        { text: fmt.dateLong(new Date()), color: C.brass, margin: [0, 2, 0, 10] },
        {
          table: {
            headerRows: 1,
            widths: ['*', 90, 90, 90, '*'],
            body: [
              ['Başlık', 'Durum', 'Son güncelleme', 'Kaydeden', 'Notlar'].map((t) => ({ text: t, style: 'th' })),
              ...rows.map((r) => [{ text: r.title, bold: true }, r.status, r.updated, r.actor, { text: r.notes, fontSize: 8, color: C.muted }]),
            ],
          },
          layout: tableLayout(),
        },
      ],
      footer: (p: number, c: number) => ({ text: `${p} / ${c}`, alignment: 'right', fontSize: 7, color: C.muted, margin: [40, 16, 40, 0] }),
      defaultStyle: { font: 'Manrope', fontSize: 9, color: C.ink, fontFeatures: NO_LIGATURES } as any,
      styles: { th: { fontSize: 7, bold: true, color: C.muted } },
    } as TDocumentDefinitions)
    .getBlob()
}
