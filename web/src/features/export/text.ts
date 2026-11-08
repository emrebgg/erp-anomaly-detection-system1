import type { FindingView } from '@/lib/findings'
import { legalLabel, statusLabel } from '@/lib/findings'
import { DISCLAIMER, tableLabel } from '@/lib/labels'

export function findingAsText(f: FindingView): string {
  const lines: string[] = []
  lines.push(`${f.id} · ${f.title}`)
  lines.push(`Durum: ${statusLabel(f.status)}${f.legalState ? ` · ${legalLabel(f.legalState)}` : ''}`)
  lines.push('')
  lines.push(f.statement ?? f.observation)
  if (f.facts.length) {
    lines.push('', 'Hesaplanan olgular:')
    for (const x of f.facts) lines.push(`  • ${x.label}: ${x.value}`)
  }
  if (f.arguments.length) {
    lines.push('', 'Mevzuat dayanağı:')
    for (const a of f.arguments) {
      lines.push(`  • ${a.law} m.${a.article} — ${legalLabel(a.state)}`)
      if (a.rule_connection) lines.push(`    ${a.rule_connection}`)
    }
  } else if (f.unmappedReason) lines.push('', `Mevzuat: ${f.unmappedReason}`)
  if (f.questions.length) {
    lines.push('', 'İstenecek belgeler:')
    for (const q of f.questions) lines.push(`  • ${q.text}`)
  }
  if (f.missing.length) {
    lines.push('', 'Eksik bilgiler:')
    for (const m of f.missing) lines.push(`  • ${m}`)
  }
  if (f.evidence.length)
    lines.push('', `İlgili kayıtlar: ${f.evidence.map((e) => `${tableLabel[e.table] ?? e.table} ${String(e.record.id ?? e.id)}`).join(', ')}`)
  lines.push('', DISCLAIMER)
  return lines.join('\n')
}

export function findingsAsMarkdown(title: string, views: FindingView[]): string {
  const out = [`# ${title}`, '', `> ${DISCLAIMER}`, '']
  for (const f of views) {
    out.push(`## ${f.id} · ${f.title}`, '', `**Durum:** ${statusLabel(f.status)}${f.legalState ? ` · ${legalLabel(f.legalState)}` : ''}`, '', f.statement ?? f.observation, '')
    if (f.facts.length) {
      out.push('| Olgu | Değer |', '|---|---|')
      for (const x of f.facts) out.push(`| ${x.label} | ${x.value} |`)
      out.push('')
    }
    for (const a of f.arguments) out.push(`- **${a.law} m.${a.article}** — ${legalLabel(a.state)}${a.url ? ` ([metin](${a.url}))` : ''}`)
    if (f.questions.length) out.push('', '**İstenecek belgeler**', ...f.questions.map((q) => `- ${q.text}`))
    out.push('')
  }
  return out.join('\n')
}
