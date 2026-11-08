import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { FileDown, FileText, FileSpreadsheet, FileJson, FileType, Table2, Check, Settings2 } from 'lucide-react'
import { Dialog, Switch } from '@/components/ui/overlay'
import { Button } from '@/components/ui/button'
import { useActions } from '@/stores/actions'
import { usePrefs } from '@/stores/prefs'
import { moduleOfResult } from '@/lib/modules'
import { cn } from '@/lib/cn'
import { SECTIONS, TEMPLATES, type ExportFormat, type SectionId, type TemplateId } from './model'
import { quickExport, runExport } from './engine'
import { toast } from 'sonner'

const FORMATS: { id: ExportFormat; label: string; hint: string; icon: React.ReactNode }[] = [
  { id: 'pdf', label: 'PDF', hint: 'Yazdırmaya ve paylaşmaya hazır', icon: <FileDown /> },
  { id: 'docx', label: 'Word', hint: 'Düzenlenebilir belge', icon: <FileText /> },
  { id: 'xlsx', label: 'Excel', hint: 'Bulgular, olgular, mevzuat, girdiler', icon: <FileSpreadsheet /> },
  { id: 'csv', label: 'CSV', hint: 'Bulgu listesi', icon: <Table2 /> },
  { id: 'md', label: 'Markdown', hint: 'Not ve wiki için', icon: <FileType /> },
  { id: 'json', label: 'JSON', hint: 'Tam sonuç ve girdi', icon: <FileJson /> },
]

export function ExportDialog() {
  const open = useActions((s) => s.exportOpen)
  const setOpen = useActions((s) => s.setExportOpen)
  const target = useActions((s) => s.exportTarget)
  const report = usePrefs((s) => s.report)
  const [format, setFormat] = useState<ExportFormat>('pdf')
  const [template, setTemplate] = useState<TemplateId>('full')
  const [sections, setSections] = useState<Set<SectionId>>(new Set(SECTIONS.map((s) => s.id)))
  const [recordsOnly, setRecordsOnly] = useState(false)
  const [busy, setBusy] = useState(false)

  const available = TEMPLATES.filter((t) => t.formats.includes(format))
  useEffect(() => {
    if (!available.some((t) => t.id === template)) setTemplate(available[0]?.id ?? 'full')
  }, [format, available, template])

  if (!target) return null
  const module = moduleOfResult(target.result)
  const structured = format === 'pdf' || format === 'docx'

  const go = async () => {
    setBusy(true)
    try {
      await runExport(target, module, { format, template, sections: [...sections], recordsOnly })
      toast.success('Belge indirildi')
      setOpen(false)
    } catch (e) {
      toast.error('Belge üretilemedi', { description: (e as Error)?.message })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={setOpen}
      size="lg"
      title="Dışa aktar"
      description={`${target.title} · belgeler bu bilgisayarda üretilir, hiçbir yere gönderilmez.`}
      footer={
        <>
          <Button asChild variant="ghost" size="sm" className="mr-auto">
            <Link to="/tercihler#rapor" onClick={() => setOpen(false)}>
              <Settings2 /> Rapor kimliği {report.institution ? `· ${report.institution}` : ''}
            </Link>
          </Button>
          <Button variant="ghost" onClick={() => setOpen(false)}>Vazgeç</Button>
          <Button variant="primary" icon={<FileDown />} loading={busy} onClick={go}>
            İndir
          </Button>
        </>
      }
    >
      <div className="space-y-6">
        <section>
          <p className="eyebrow mb-2">Biçim</p>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {FORMATS.map((f) => (
              <button
                key={f.id}
                type="button"
                onClick={() => setFormat(f.id)}
                aria-pressed={format === f.id}
                className={cn(
                  'flex items-start gap-3 rounded-lg border p-3 text-left transition-all [&_svg]:size-5 [&_svg]:shrink-0',
                  format === f.id ? 'border-brass bg-brass-soft/60 [&_svg]:text-brass' : 'border-line hover:border-line-strong [&_svg]:text-muted',
                )}
              >
                {f.icon}
                <span>
                  <span className="block text-sm font-bold text-ink">{f.label}</span>
                  <span className="block text-xs text-muted">{f.hint}</span>
                </span>
              </button>
            ))}
          </div>
        </section>

        {available.length > 1 && (
          <section>
            <p className="eyebrow mb-2">Şablon</p>
            <div className="grid gap-2 sm:grid-cols-2">
              {available.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTemplate(t.id)}
                  aria-pressed={template === t.id}
                  className={cn('relative rounded-lg border p-3 text-left transition-all', template === t.id ? 'border-brass bg-brass-soft/40' : 'border-line hover:border-line-strong')}
                >
                  {template === t.id && <Check className="absolute right-3 top-3 size-4 text-brass" />}
                  <span className="block text-sm font-bold text-ink">{t.label}</span>
                  <span className="mt-0.5 block pr-6 text-xs text-muted">{t.description}</span>
                </button>
              ))}
            </div>
          </section>
        )}

        {structured && template === 'full' && (
          <section>
            <p className="eyebrow mb-2">İçerik</p>
            <div className="grid grid-cols-2 gap-x-6 gap-y-1 sm:grid-cols-3">
              {SECTIONS.map((s) => (
                <label key={s.id} className="flex h-8 cursor-pointer items-center gap-2 text-sm text-ink-2">
                  <input
                    type="checkbox"
                    className="size-4 accent-[var(--brass)]"
                    checked={sections.has(s.id)}
                    onChange={(e) => {
                      const n = new Set(sections)
                      if (e.target.checked) n.add(s.id)
                      else n.delete(s.id)
                      setSections(n)
                    }}
                  />
                  {s.label}
                </label>
              ))}
            </div>
          </section>
        )}

        {(structured || format === 'json') && (
          <Switch
            id="records-only"
            checked={recordsOnly}
            onChange={setRecordsOnly}
            label="Yalnız kayıtlar (otomatik sonuç hariç)"
            description="İnsan değerlendirmesi veya dış paylaşım için hesaplanan olgu ve model metinlerini çıkarır."
          />
        )}

        <div className="flex flex-wrap gap-2 rounded-lg bg-surface-2/60 p-3">
          <span className="w-full text-xs font-semibold text-muted">Tek tıkla:</span>
          <Button size="sm" onClick={() => quickExport(target, module, 'pdf', 'summary')}>Yönetici özeti · PDF</Button>
          <Button size="sm" onClick={() => quickExport(target, module, 'docx', 'request')}>Belge talep yazısı · Word</Button>
          <Button size="sm" onClick={() => quickExport(target, module, 'pdf', 'cards')}>Bulgu kartları · PDF</Button>
          <Button size="sm" onClick={() => quickExport(target, module, 'xlsx', 'full')}>Çalışma kitabı · Excel</Button>
        </div>
      </div>
    </Dialog>
  )
}
