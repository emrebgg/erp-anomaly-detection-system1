import type { ReportModel } from './model'
import { inputTables, recordEntries } from './model'
import { findingStatus, legalState, tableLabel } from '@/lib/labels'
import { fmt } from '@/lib/format'
import { rationaleText } from '@/lib/findings'

const FILL: Record<string, string> = { critical: 'FFFCEBE9', serious: 'FFFDEFE4', warning: 'FFFBF3D9', good: 'FFE5F3EA', info: 'FFE7EEF6', neutral: 'FFF1EFEA', brass: 'FFF3ECDF' }

async function lib() {
  const mod: any = await import('exceljs')
  return mod.default ?? mod
}

function styleHeader(ws: any) {
  const row = ws.getRow(1)
  row.font = { bold: true, color: { argb: 'FF3A3C41' }, size: 10 }
  row.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FFF1EFEA' } }
  row.alignment = { vertical: 'middle' }
  row.height = 22
  ws.views = [{ state: 'frozen', ySplit: 1 }]
  ws.autoFilter = { from: { row: 1, column: 1 }, to: { row: 1, column: ws.columnCount } }
}

export async function renderXlsx(m: ReportModel): Promise<Blob> {
  const ExcelJS = await lib()
  const wb = new ExcelJS.Workbook()
  wb.creator = m.identity.preparer || 'Cerno'
  wb.created = m.generatedAt
  wb.title = m.title
  if (m.recordsOnly) {
    const ws = wb.addWorksheet('Kaynak kayıtları')
    ws.columns = [{ header: 'Alan', key: 'field', width: 55 }, { header: 'Kaynak değeri', key: 'value', width: 80 }]
    for (const [field, value] of recordEntries(m.input)) ws.addRow({ field, value }).alignment = { wrapText: true, vertical: 'top' }
    styleHeader(ws)
    return new Blob([await wb.xlsx.writeBuffer()], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
  }

  const s = wb.addWorksheet('Özet', { properties: { tabColor: { argb: 'FF8A6A35' } } })
  s.columns = [{ width: 34 }, { width: 70 }]
  s.addRow([m.title]).font = { size: 18, bold: true }
  s.addRow([m.moduleTitle]).font = { color: { argb: 'FF8A6A35' }, bold: true }
  s.addRow([])
  ;[
    ['Kurum', [m.identity.institution, m.identity.unit].filter(Boolean).join(' · ') || '—'],
    ['Hazırlayan', m.identity.preparer || '—'],
    ['Rapor tarihi', fmt.dateLong(m.generatedAt)],
    ...(m.status ? [['Takip durumu', m.status]] : []),
    ...m.stats.map((x) => [x.label, Number(x.value)]),
    [],
    ...m.context,
    [],
    ...m.hashes,
    [],
    ['Not', m.disclaimer],
  ].forEach((r) => {
    const row = s.addRow(r)
    row.getCell(1).font = { color: { argb: 'FF62656C' } }
    row.getCell(2).alignment = { wrapText: true, vertical: 'top' }
  })

  const f = wb.addWorksheet('Bulgular')
  f.columns = [
    { header: 'Bulgu', key: 'id', width: 16 },
    { header: 'Başlık', key: 'title', width: 38 },
    { header: 'Kontrol', key: 'control', width: 18 },
    { header: 'Durum', key: 'status', width: 16 },
    { header: 'Mevzuat durumu', key: 'legal', width: 28 },
    { header: 'Gözlem', key: 'obs', width: 70 },
    { header: 'Dayanak', key: 'basis', width: 44 },
    { header: 'İstenecek belgeler', key: 'q', width: 60 },
    { header: 'Kanıt kayıtları', key: 'ev', width: 40 },
  ]
  for (const x of m.findings) {
    const row = f.addRow({
      id: x.id,
      title: x.title,
      control: x.control,
      status: findingStatus[x.status]?.label ?? x.status,
      legal: x.legalState ? (legalState[x.legalState]?.label ?? x.legalState) : '—',
      obs: x.statement ?? x.observation,
      basis: x.arguments.map((a) => `${a.law} m.${a.article}`).join('\n') || x.unmappedReason || '—',
      q: [...x.questions.map((q) => q.text), ...x.missing].join('\n'),
      ev: x.evidence.map((e) => `${tableLabel[e.table] ?? e.table} ${String(e.record.id ?? e.id)}`).join(', '),
    })
    row.alignment = { wrapText: true, vertical: 'top' }
    const tone = x.legalState ? legalState[x.legalState]?.tone : findingStatus[x.status]?.tone
    if (tone) row.getCell('legal').fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: FILL[tone] } }
    const st = findingStatus[x.status]?.tone
    if (st) row.getCell('status').fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: FILL[st] } }
  }
  styleHeader(f)

  const o = wb.addWorksheet('Olgular')
  o.columns = [
    { header: 'Bulgu', key: 'f', width: 16 },
    { header: 'Olgu', key: 'label', width: 44 },
    { header: 'Değer', key: 'value', width: 24 },
    { header: 'Kanıt', key: 'ev', width: 40 },
  ]
  for (const x of m.findings) for (const fact of x.facts) o.addRow({ f: x.id, label: fact.label, value: fact.value, ev: fact.evidence_ids.join(', ') })
  styleHeader(o)

  const l = wb.addWorksheet('Mevzuat')
  l.columns = [
    { header: 'Bulgu', key: 'f', width: 16 },
    { header: 'Kanun', key: 'law', width: 40 },
    { header: 'Madde', key: 'art', width: 18 },
    { header: 'Durum', key: 'st', width: 28 },
    { header: 'Hükmün koşulu', key: 'norm', width: 60 },
    { header: 'İlgisi', key: 'conn', width: 60 },
    { header: 'Bağlantı', key: 'url', width: 40 },
  ]
  for (const x of m.findings)
    for (const a of x.arguments) {
      const row = l.addRow({ f: x.id, law: a.law, art: a.article, st: legalState[a.state]?.label ?? a.state, norm: a.norm_paraphrase ?? '', conn: a.rule_connection ?? '', url: a.url ?? '' })
      row.alignment = { wrapText: true, vertical: 'top' }
      if (a.url) row.getCell('url').value = { text: a.url, hyperlink: a.url }
    }
  styleHeader(l)

  const q = wb.addWorksheet('Sorular')
  q.columns = [
    { header: 'Bulgu', key: 'f', width: 16 },
    { header: 'Tür', key: 't', width: 22 },
    { header: 'Metin', key: 'x', width: 100 },
  ]
  for (const x of m.findings) {
    x.questions.forEach((it) => q.addRow({ f: x.id, t: 'İstenecek belge / soru', x: it.text }))
    x.missing.forEach((it) => q.addRow({ f: x.id, t: 'Eksik bilgi', x: it }))
    x.counterpoints.forEach((it) => q.addRow({ f: x.id, t: 'Alternatif açıklama', x: it.text }))
  }
  styleHeader(q)

  const k = wb.addWorksheet('Kontroller')
  k.columns = [
    { header: 'Kontrol', key: 'id', width: 30 },
    { header: 'Başlık', key: 't', width: 44 },
    { header: 'Durum', key: 's', width: 18 },
    { header: 'Ayrıntı', key: 'd', width: 80 },
  ]
  for (const c of m.checks) k.addRow({ id: c.id, t: c.title, s: findingStatus[c.status]?.label ?? c.status, d: c.detail })
  styleHeader(k)

  for (const t of inputTables(m.input)) {
    const name = t.name.replace(/\s*[\\/?*[\]:]\s*/g, ' - ').slice(0, 31)
    if (wb.getWorksheet(name)) continue
    const ws = wb.addWorksheet(name)
    const keys = [...new Set(t.rows.flatMap((r) => Object.keys(r)))]
    ws.columns = keys.map((key) => ({ header: key, key, width: Math.min(40, Math.max(12, key.length + 4)) }))
    t.rows.forEach((r) => ws.addRow(Object.fromEntries(keys.map((key) => [key, typeof r[key] === 'object' && r[key] !== null ? JSON.stringify(r[key]) : (r[key] as any)]))))
    styleHeader(ws)
  }

  if (m.result.process_review) {
    const ws = wb.addWorksheet('Süreç bulguları')
    ws.columns = [{ header: 'Süreç', key: 'process', width: 24 }, { header: 'Bulgu', key: 'finding', width: 24 }, { header: 'Başlık', key: 'title', width: 50 }, { header: 'Durum', key: 'status', width: 24 }]
    for (const finding of m.result.process_review.findings) ws.addRow({ process: finding.process_id, finding: finding.id, title: finding.title, status: findingStatus[finding.status]?.label ?? finding.status }).alignment = { wrapText: true, vertical: 'top' }
    styleHeader(ws)
  }
  if (!m.recordsOnly) {
    const groups: [string, Record<string, any>[]][] = [
      ['Model gerekçesi', m.result.model_rationales?.attempts ?? []],
      ['RAG açıklaması', m.result.rag_rationales?.attempts ?? []],
      ['Süreç açıklaması', m.result.process_rag_rationales?.attempts ?? []],
    ]
    if (groups.some(([, attempts]) => attempts.length)) {
      const ws = wb.addWorksheet('Açıklamalar')
      ws.columns = [
        { header: 'Tür', key: 'type', width: 22 }, { header: 'Alan', key: 'section', width: 16 },
        { header: 'Bulgu', key: 'finding', width: 22 }, { header: 'Dayanak', key: 'argument', width: 24 },
        { header: 'Durum', key: 'status', width: 30 }, { header: 'Açıklama', key: 'text', width: 100 },
        { header: 'Tanılama', key: 'failure', width: 28 }, { header: 'Oluşturma', key: 'at', width: 24 },
      ]
      for (const [type, attempts] of groups) for (const attempt of attempts) {
        const finding = m.findings.find(f => f.id === attempt.finding_id && (!attempt.section || f.section === attempt.section))
        const argument = finding?.arguments.find(a => a.id === attempt.argument_id)
        const state = attempt.mode ?? attempt.status
        ws.addRow({ type, section: attempt.section ?? (type === 'Süreç açıklaması' ? 'process' : 'main'), finding: attempt.finding_id,
          argument: attempt.argument_id ?? '', status: state === 'llm_draft' ? 'Model taslağı' : state === 'fallback' ? 'Kaynaklı gerekçe korundu' : state === 'rejected' ? 'Model yanıtı reddedildi' : state === 'abstained' ? 'Model çekimser kaldı' : 'Model kullanılamadı',
          text: rationaleText(attempt, argument) ?? '', failure: attempt.failure_code ?? '', at: attempt.generated_at ?? '',
        }).alignment = { wrapText: true, vertical: 'top' }
      }
      styleHeader(ws)
    }
  }

  const buf = await wb.xlsx.writeBuffer()
  return new Blob([buf], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
}

export async function renderTrackerXlsx(rows: Record<string, unknown>[], title: string): Promise<Blob> {
  const ExcelJS = await lib()
  const wb = new ExcelJS.Workbook()
  const ws = wb.addWorksheet('Takip çizelgesi')
  ws.columns = [
    { header: 'Başlık', key: 'title', width: 44 },
    { header: 'Durum', key: 'status', width: 18 },
    { header: 'Notlar', key: 'notes', width: 70 },
    { header: 'Kaydeden', key: 'actor', width: 20 },
    { header: 'Oluşturma', key: 'created', width: 20 },
    { header: 'Son güncelleme', key: 'updated', width: 20 },
    { header: 'Sürüm', key: 'revision', width: 8 },
    { header: 'Kaynak', key: 'origin', width: 10 },
    { header: 'Kimlik', key: 'id', width: 38 },
  ]
  rows.forEach((r) => (ws.addRow(r).alignment = { wrapText: true, vertical: 'top' }))
  styleHeader(ws)
  wb.title = title
  const buf = await wb.xlsx.writeBuffer()
  return new Blob([buf], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
}
