import { useCallback, useEffect, useRef, useState } from 'react'
import { FileUp, X, FileWarning, Bookmark, BookmarkPlus, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import type { Context } from '@/lib/api/types'
import type { ApiIssue } from '@/lib/api/client'
import { country, dataOrigin, institutionType, scope } from '@/lib/labels'
import { Field, Input, NativeSelect, Badge } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Dialog, Menu, MenuContent, MenuItem, MenuLabel, MenuSep, MenuTrigger } from '@/components/ui/overlay'
import { usePrefs, type ContextTemplate } from '@/stores/prefs'
import { cn } from '@/lib/cn'
import { fmt } from '@/lib/format'

export function ContextForm({
  value,
  onChange,
  showAcceptance = true,
  readOnly,
}: {
  value: Context
  onChange: (c: Context) => void
  showAcceptance?: boolean
  readOnly?: boolean
}) {
  const set = <K extends keyof Context>(k: K, v: Context[K]) => onChange({ ...value, [k]: v })
  const templates = usePrefs((s) => s.contextTemplates)
  const setPrefs = usePrefs((s) => s.set)
  const [naming, setNaming] = useState(false)
  const [name, setName] = useState('')
  const privateInst = value.institution_type === 'private_hospital' || value.institution_type === 'private_company'
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Badge tone={value.data_origin === 'user_supplied' ? 'neutral' : 'brass'} dot>
            {dataOrigin[value.data_origin] ?? value.data_origin}
          </Badge>
        </div>
        <Menu>
          <MenuTrigger asChild>
            <Button size="sm" variant="ghost" icon={<Bookmark />} disabled={readOnly}>
              Bağlam şablonları
            </Button>
          </MenuTrigger>
          <MenuContent>
            <MenuLabel>Kayıtlı bağlamlar</MenuLabel>
            {templates.length === 0 && <p className="px-2.5 py-2 text-xs text-muted">Henüz şablon yok.</p>}
            {templates.map((t) => (
              <div key={t.id} className="flex items-center">
                <MenuItem
                  onSelect={() => {
                    onChange({ ...value, ...t.context, audit_date: value.audit_date })
                    toast.success(`“${t.name}” uygulandı`)
                  }}
                >
                  {t.name}
                </MenuItem>
                <button
                  className="mr-1 grid size-7 place-items-center rounded text-muted hover:bg-critical-soft hover:text-critical"
                  aria-label={`${t.name} şablonunu sil`}
                  onClick={() => setPrefs({ contextTemplates: templates.filter((x) => x.id !== t.id) })}
                >
                  <Trash2 className="size-3.5" />
                </button>
              </div>
            ))}
            <MenuSep />
            <MenuItem icon={<BookmarkPlus />} onSelect={() => setNaming(true)}>
              Bu bağlamı şablon olarak kaydet
            </MenuItem>
          </MenuContent>
        </Menu>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Field label="İnceleme / işlem tarihi" htmlFor="ctx-date" hint="Bu tarihten sonraki kayıtlar kullanılamaz.">
          <Input id="ctx-date" type="date" value={value.audit_date} onChange={(e) => set('audit_date', e.target.value)} disabled={readOnly} />
        </Field>
        <Field label="Kurum türü" htmlFor="ctx-inst">
          <NativeSelect id="ctx-inst" value={value.institution_type} onChange={(v) => set('institution_type', v as Context['institution_type'])} options={institutionType} disabled={readOnly} />
        </Field>
        <Field label="Ülke" htmlFor="ctx-country">
          <NativeSelect id="ctx-country" value={value.country} onChange={(v) => set('country', v as Context['country'])} options={country} disabled={readOnly} />
        </Field>
        <Field label="4734 kapsamı" htmlFor="ctx-4734" hint="Kamu ihale mevzuatı">
          <NativeSelect id="ctx-4734" value={value.procurement_scope} onChange={(v) => set('procurement_scope', v as Context['procurement_scope'])} options={scope} disabled={readOnly} />
        </Field>
        <Field label="5018 bütçe kapsamı" htmlFor="ctx-5018" error={privateInst && value.budget_scope === 'included' ? 'Özel kurum için 5018 kapsamı dahil seçilemez.' : undefined}>
          <NativeSelect id="ctx-5018" value={value.budget_scope} onChange={(v) => set('budget_scope', v as Context['budget_scope'])} options={scope} disabled={readOnly} />
        </Field>
        {showAcceptance && (
          <Field label="Muayene ve kabul kapsamı" htmlFor="ctx-acc">
            <NativeSelect id="ctx-acc" value={value.acceptance_scope} onChange={(v) => set('acceptance_scope', v as Context['acceptance_scope'])} options={scope} disabled={readOnly} />
          </Field>
        )}
        <Field label="Kapsam dayanağı" htmlFor="ctx-ref" optional className="sm:col-span-2">
          <Input id="ctx-ref" value={value.scope_reference} maxLength={500} onChange={(e) => set('scope_reference', e.target.value)} placeholder="ör. kuruluş kanunu, statü yazısı" disabled={readOnly} />
        </Field>
        {showAcceptance && (
          <Field label="Kabul kapsamı dayanağı" htmlFor="ctx-accref" optional className="sm:col-span-2">
            <Input id="ctx-accref" value={value.acceptance_scope_reference} maxLength={500} onChange={(e) => set('acceptance_scope_reference', e.target.value)} disabled={readOnly} />
          </Field>
        )}
      </div>
      <Dialog
        open={naming}
        onOpenChange={setNaming}
        title="Bağlamı şablon olarak kaydet"
        description="Kurum türü, ülke ve kapsam seçimleri saklanır; tarih her incelemede ayrıca girilir."
        size="sm"
        footer={
          <>
            <Button variant="ghost" onClick={() => setNaming(false)}>
              Vazgeç
            </Button>
            <Button
              variant="primary"
              disabled={!name.trim()}
              onClick={() => {
                const rest = { ...value } as Partial<Context>
                delete rest.audit_date
                delete rest.data_origin
                setPrefs({ contextTemplates: [...templates, { id: crypto.randomUUID(), name: name.trim(), context: rest as ContextTemplate['context'] }] })
                setNaming(false)
                setName('')
                toast.success('Bağlam şablonu kaydedildi')
              }}
            >
              Kaydet
            </Button>
          </>
        }
      >
        <Field label="Şablon adı" htmlFor="tpl-name">
          <Input id="tpl-name" autoFocus value={name} onChange={(e) => setName(e.target.value)} placeholder="ör. Şehir Hastanesi · kamu" />
        </Field>
      </Dialog>
    </div>
  )
}

export function ImportPanel({
  accepts,
  limits,
  onFile,
  busy,
  issues,
  warnings,
  onClearIssues,
  openSignal,
}: {
  accepts: string
  limits: string
  onFile: (f: File) => void
  busy?: boolean
  issues?: ApiIssue[]
  warnings?: string[]
  onClearIssues?: () => void
  openSignal?: number
}) {
  const ref = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  useEffect(() => {
    if (openSignal) ref.current?.click()
  }, [openSignal])
  const pick = useCallback(
    (f?: File | null) => {
      if (!f) return
      const ok = accepts.split(',').some((ext) => f.name.toLowerCase().endsWith(ext.trim()))
      if (!ok) return toast.error('Bu dosya türü desteklenmiyor', { description: `Kabul edilenler: ${accepts}` })
      if (f.size > 1048576) return toast.error('Dosya 1 MB sınırını aşıyor', { description: `${f.name} · ${fmt.bytes(f.size)}` })
      onFile(f)
    },
    [accepts, onFile],
  )
  return (
    <div>
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setOver(false)
          pick(e.dataTransfer.files?.[0])
        }}
        className={cn(
          'group relative flex flex-col items-center justify-center gap-3 rounded-lg border border-dashed px-6 py-8 text-center transition-all duration-200',
          over ? 'border-brass bg-brass-soft' : 'border-line-strong bg-surface-2/40 hover:border-muted',
        )}
      >
        <span className={cn('grid size-12 place-items-center rounded-full border bg-surface text-brass transition-transform', over ? 'scale-110 border-brass' : 'border-line')}>
          <FileUp className="size-5" />
        </span>
        <div>
          <p className="font-semibold text-ink">{over ? 'Bırakın, hemen önizleyelim' : 'Dosyanızı buraya sürükleyin'}</p>
          <p className="mt-1 text-xs text-muted">{limits}</p>
        </div>
        <Button size="sm" variant="primary" loading={busy} onClick={() => ref.current?.click()}>
          Dosya seç
        </Button>
        <input
          ref={ref}
          type="file"
          accept={accepts}
          aria-label="Dosya seç"
          className="sr-only"
          tabIndex={-1}
          onChange={(e) => {
            pick(e.target.files?.[0])
            e.target.value = ''
          }}
        />
      </div>
      {!!issues?.length && (
        <div className="mt-4 overflow-hidden rounded-lg border border-critical/30">
          <div className="flex items-center justify-between gap-3 bg-critical-soft px-4 py-2.5">
            <p className="flex items-center gap-2 text-sm font-semibold text-critical">
              <FileWarning className="size-4" /> Düzeltilmesi gereken alanlar · {issues.length}
            </p>
            {onClearIssues && (
              <Button size="icon-sm" variant="ghost" aria-label="Hata listesini kapat" onClick={onClearIssues}>
                <X />
              </Button>
            )}
          </div>
          <div className="max-h-64 overflow-auto">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 bg-surface text-xs font-semibold text-muted">
                <tr>
                  <th className="px-4 py-2">Sayfa</th>
                  <th className="px-4 py-2">Satır</th>
                  <th className="px-4 py-2">Alan</th>
                  <th className="px-4 py-2">Sorun</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {issues.map((i, k) => (
                  <tr key={k}>
                    <td className="px-4 py-2 font-medium">{i.sheet ?? '—'}</td>
                    <td className="tnum px-4 py-2">{i.row ?? '—'}</td>
                    <td className="px-4 py-2 font-mono text-xs">{i.field ?? '—'}</td>
                    <td className="px-4 py-2 text-ink-2">{i.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {!!warnings?.length && (
        <details className="mt-3 rounded-lg border border-warning/30 bg-warning-soft px-4 py-2.5 text-sm">
          <summary className="font-semibold text-warning">Aktarım uyarıları · {warnings.length}</summary>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-ink-2">
            {warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}

export function SaveDialog({
  open,
  onOpenChange,
  defaultTitle,
  onSave,
  saving,
}: {
  open: boolean
  onOpenChange: (o: boolean) => void
  defaultTitle: string
  onSave: (title: string, actor: string) => void
  saving?: boolean
}) {
  const actorPref = usePrefs((s) => s.actor)
  const setPrefs = usePrefs((s) => s.set)
  const [title, setTitle] = useState(defaultTitle)
  const [actor, setActor] = useState(actorPref)
  useEffect(() => {
    if (open) {
      setTitle(defaultTitle)
      setActor(actorPref)
    }
  }, [open, defaultTitle, actorPref])
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="İncelemeyi kaydet"
      description="Kayıt bu bilgisayarda saklanır. Daha sonra durum, not ve geçmişle takip edebilirsiniz."
      size="sm"
      footer={
        <>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            Vazgeç
          </Button>
          <Button
            variant="primary"
            loading={saving}
            disabled={!title.trim()}
            onClick={() => {
              if (actor.trim() !== actorPref) setPrefs({ actor: actor.trim() })
              onSave(title.trim(), actor.trim() || 'Yerel kullanıcı')
            }}
          >
            Kaydet
          </Button>
        </>
      }
    >
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault()
          if (title.trim()) onSave(title.trim(), actor.trim() || 'Yerel kullanıcı')
        }}
      >
        <Field label="İnceleme adı" htmlFor="save-title">
          <Input id="save-title" autoFocus value={title} maxLength={180} onChange={(e) => setTitle(e.target.value)} />
        </Field>
        <Field label="Notlarda kullanılacak ad" htmlFor="save-actor" optional hint="Bu ad yalnız kayıt geçmişinde görünür; kimlik doğrulaması yapılmaz.">
          <Input id="save-actor" value={actor} maxLength={120} onChange={(e) => setActor(e.target.value)} placeholder="Yerel kullanıcı" />
        </Field>
        <button type="submit" className="sr-only" tabIndex={-1} aria-hidden="true">
          Kaydet
        </button>
      </form>
    </Dialog>
  )
}
