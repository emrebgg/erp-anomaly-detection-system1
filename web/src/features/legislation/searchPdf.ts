import type { TDocumentDefinitions } from 'pdfmake/interfaces'
import type { RetrieveResult } from '@/lib/api/types'
import { pdfMake, NO_LIGATURES } from '@/features/export/pdf'
import { fmt } from '@/lib/format'

export async function buildSearchPdf(query: string, operation: string, date: string, r: RetrieveResult): Promise<Blob> {
  const pm = await pdfMake()
  const doc: TDocumentDefinitions = {
    pageSize: 'A4',
    pageMargins: [48, 56, 48, 52],
    content: [
      { text: 'MEVZUAT ARAMASI', fontSize: 7, bold: true, color: '#62656C', characterSpacing: 1.4 },
      { text: `“${query}”`, font: 'Serif', fontSize: 26, margin: [0, 6, 0, 2] },
      { text: `${operation} · ${fmt.dateLong(date)} · ${r.matches.length} kaynak`, color: '#8A6A35', margin: [0, 0, 0, 14] },
      ...r.matches.flatMap((m) => [
        { text: [{ text: `${m.law} `, bold: true }, { text: `m.${m.article}`, color: '#8A6A35', bold: true }], margin: [0, 10, 0, 2] },
        { text: m.title, fontSize: 9, color: '#3A3C41', margin: [0, 0, 0, 4] },
        ...m.excerpts.map((x) => ({ text: x.text, italics: true, fontSize: 8.5, margin: [10, 2, 0, 2] })),
        ...(m.url ? [{ text: m.url, link: m.url, fontSize: 7, color: '#8A6A35' }] : []),
      ]),
      { text: 'Arama sonuçları kaynak önerisidir; hukuki değerlendirme değildir.', fontSize: 7.5, italics: true, color: '#62656C', margin: [0, 18, 0, 0] },
    ] as any,
    footer: (p: number, c: number) => ({ text: `${p} / ${c}`, alignment: 'right', fontSize: 7, color: '#62656C', margin: [48, 16, 48, 0] }),
    defaultStyle: { font: 'Manrope', fontSize: 9.5, color: '#121316', fontFeatures: NO_LIGATURES } as any,
  }
  return pm.createPdf(doc).getBlob()
}
