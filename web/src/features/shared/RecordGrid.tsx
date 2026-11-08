import { memo, useCallback, useMemo, useRef, useState } from 'react'
import { toast } from 'sonner'
import {
  Plus,
  Trash2,
  CopyPlus,
  ClipboardPaste,
  Columns3,
  ArrowDownToLine,
  PanelRightOpen,
  CircleAlert,
  MoreHorizontal,
  Eraser,
} from 'lucide-react'
import type { Row } from '@/lib/api/types'
import { blankRow, coerce, type Col, type TableDef } from '@/lib/schema'
import type { CellIssue } from '@/lib/validate'
import { parseTsv, matchHeader } from '@/lib/tsv'
import { cn } from '@/lib/cn'
import { Button } from '@/components/ui/button'
import { Menu, MenuCheck, MenuContent, MenuItem, MenuLabel, MenuSep, MenuTrigger, Sheet, Tip } from '@/components/ui/overlay'
import { EmptyState, Field } from '@/components/ui/primitives'

export interface GridProps {
  def: TableDef
  rows: Row[]
  onChange: (rows: Row[], opts?: { history?: boolean }) => void
  issues: CellIssue[]
  refIds: Record<string, string[]>
  highlight?: Set<string>
  changed?: Set<string>
  onSelectRow?: (id: string | null) => void
  selectedId?: string | null
  parentId?: string
  readOnly?: boolean
}

const cellBase =
  'h-[calc(var(--row)-8px)] w-full min-w-0 rounded-[5px] border border-transparent bg-transparent px-2 text-[0.8125rem] text-ink outline-none transition-colors hover:border-line focus:border-brass focus:bg-surface focus:ring-2 focus:ring-brass/20'

function Cell({
  col,
  value,
  onChange,
  onFocus,
  issue,
  listId,
  readOnly,
}: {
  col: Col
  value: unknown
  onChange: (v: unknown) => void
  onFocus: () => void
  issue?: string
  listId?: string
  readOnly?: boolean
}) {
  const invalid = !!issue
  const common = {
    onFocus,
    'aria-invalid': invalid || undefined,
    'aria-label': col.label,
    title: issue,
    disabled: readOnly,
  }
  if (col.type === 'bool')
    return (
      <div className="flex h-full items-center justify-center">
        <input
          type="checkbox"
          checked={!!value}
          onChange={(e) => onChange(e.target.checked)}
          className="size-4 accent-[var(--brass)]"
          {...common}
        />
      </div>
    )
  if (col.type === 'enum')
    return (
      <select
        value={String(value ?? '')}
        onChange={(e) => onChange(e.target.value)}
        className={cn(cellBase, 'cursor-pointer pr-6', invalid && '!border-critical/60 bg-critical-soft', value === '' && 'text-muted')}
        {...common}
      >
        {(col.explicit || value === '') && (
          <option value="" disabled>
            Seçin…
          </option>
        )}
        {Object.entries(col.options ?? {}).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </select>
    )
  const isDate = col.type === 'date' || col.type === 'optdate'
  const isNum = ['money', 'money0', 'optmoney', 'qty', 'price', 'int', 'optint'].includes(col.type)
  return (
    <input
      type={isDate ? 'date' : 'text'}
      inputMode={isNum ? 'decimal' : undefined}
      value={value === null || value === undefined ? '' : String(value)}
      onChange={(e) => onChange(e.target.value)}
      list={listId}
      placeholder={col.type === 'currency' ? 'TRY' : undefined}
      maxLength={col.max}
      className={cn(cellBase, isNum && 'text-right tnum', col.type === 'id' && 'font-mono text-[0.75rem]', invalid && '!border-critical/60 bg-critical-soft')}
      {...common}
    />
  )
}

const MemoCell = memo(Cell)

export function RecordGrid({
  def,
  rows,
  onChange,
  issues,
  refIds,
  highlight,
  changed,
  onSelectRow,
  selectedId,
  parentId,
  readOnly,
}: GridProps) {
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [hidden, setHidden] = useState<Set<string>>(new Set())
  const [focus, setFocus] = useState<{ row: number; key: string } | null>(null)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [sheetRow, setSheetRow] = useState<number | null>(null)
  const editing = useRef<string | null>(null)
  const rowsRef = useRef(rows)
  rowsRef.current = rows

  const cols = useMemo(
    () => def.cols.filter((c) => (showAdvanced || !c.advanced) && !hidden.has(c.key) && !(parentId && c.key === '__parent')),
    [def.cols, showAdvanced, hidden, parentId],
  )
  const issueMap = useMemo(() => {
    const m = new Map<string, string>()
    for (const i of issues) if (i.row >= 0) m.set(`${i.row}:${i.key}`, i.message)
    return m
  }, [issues])
  const rowIssues = useMemo(() => {
    const m = new Map<number, number>()
    for (const i of issues) if (i.row >= 0) m.set(i.row, (m.get(i.row) ?? 0) + 1)
    return m
  }, [issues])
  const hiddenIssueCount = useMemo(
    () => issues.filter((i) => i.row >= 0 && !cols.some((c) => c.key === i.key)).length,
    [issues, cols],
  )

  const setCell = useCallback(
    (ri: number, key: string, v: unknown) => {
      const token = `${ri}:${key}`
      const history = editing.current !== token
      editing.current = token
      const next = rowsRef.current.slice()
      next[ri] = { ...next[ri], [key]: v }
      onChange(next, { history })
    },
    [onChange],
  )

  const add = (n = 1) => {
    const base = rows.length
    const extra = Array.from({ length: n }, (_, i) => blankRow(def, base + i, parentId))
    onChange([...rows, ...extra])
    setTimeout(() => {
      const el = document.querySelector<HTMLElement>(`[data-grid="${def.key}"] tbody tr:last-child input, [data-grid="${def.key}"] tbody tr:last-child select`)
      el?.focus()
    }, 30)
  }
  const removeRows = (idx: number[]) => {
    const set = new Set(idx)
    onChange(rows.filter((_, i) => !set.has(i)))
    setSelected(new Set())
    toast(`${idx.length} satır silindi`, {
      action: { label: 'Geri al', onClick: () => onChange(rows) },
    })
  }
  const duplicate = (i: number) => {
    const copy = { ...rows[i], id: `${String(rows[i].id ?? def.singular)}-kopya` }
    const next = rows.slice()
    next.splice(i + 1, 0, copy)
    onChange(next)
  }
  const fillDown = () => {
    if (!focus) return toast('Önce kaynak hücreyi seçin.')
    const v = rows[focus.row]?.[focus.key]
    const targets = selected.size ? [...selected] : rows.map((_, i) => i).filter((i) => i > focus.row)
    const next = rows.map((r, i) => (targets.includes(i) && i !== focus.row ? { ...r, [focus.key]: v } : r))
    onChange(next)
    toast(`${targets.length} satıra dolduruldu`)
  }

  const applyPaste = (text: string) => {
    const grid = parseTsv(text)
    if (!grid.length) return false
    if (grid.length === 1 && grid[0].length === 1) return false
    const header = matchHeader(grid[0], def.cols)
    const body = header ? grid.slice(1) : grid
    const startRow = header ? rows.length : (focus?.row ?? rows.length)
    const startColIndex = header ? 0 : Math.max(0, cols.findIndex((c) => c.key === focus?.key))
    const keys = header ?? cols.slice(startColIndex).map((c) => c.key)
    const next = rows.slice()
    body.forEach((line, i) => {
      const ri = startRow + i
      const base = next[ri] ?? blankRow(def, ri, parentId)
      const row = { ...base }
      line.forEach((raw, j) => {
        const key = keys[j]
        if (!key) return
        const col = def.cols.find((c) => c.key === key)
        if (col) row[key] = col.type === 'bool' ? coerce(col, raw) : coerce(col, raw) ?? raw
      })
      next[ri] = row
    })
    if (next.length > def.max) {
      toast.error(`${def.label}: en fazla ${def.max} satır`, { description: 'Fazla satırlar alınmadı.' })
      next.length = def.max
    }
    onChange(next)
    toast.success(`${body.length} satır yapıştırıldı`, {
      description: header ? 'Başlıklar sütunlarla eşleştirildi.' : 'Seçili hücreden itibaren yerleştirildi.',
      action: { label: 'Geri al', onClick: () => onChange(rows) },
    })
    return true
  }

  const onPaste = (e: React.ClipboardEvent) => {
    if (readOnly) return
    const text = e.clipboardData.getData('text/plain')
    if (applyPaste(text)) e.preventDefault()
  }

  const pasteFromClipboard = async () => {
    try {
      const text = await navigator.clipboard.readText()
      if (!applyPaste(text)) toast('Panoda tablo verisi bulunamadı', { description: 'Excel’de hücreleri seçip kopyalayın.' })
    } catch {
      toast('Panoya erişilemedi', { description: 'Bir hücreyi seçip Ctrl+V ile yapıştırın.' })
    }
  }

  const advancedCount = def.cols.filter((c) => c.advanced).length

  return (
    <div className="flex flex-col" data-grid={def.key}>
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-3 py-2">
        <Button size="sm" variant="ghost" icon={<Plus />} onClick={() => add()} disabled={readOnly || rows.length >= def.max}>
          Satır ekle
        </Button>
        <Button size="sm" variant="ghost" icon={<ClipboardPaste />} onClick={pasteFromClipboard} disabled={readOnly}>
          Excel’den yapıştır
        </Button>
        <Tip content={focus ? 'Seçili hücrenin değerini aşağıdaki (veya işaretli) satırlara kopyalar' : 'Önce bir hücre seçin'}>
          <Button size="sm" variant="ghost" icon={<ArrowDownToLine />} onClick={fillDown} disabled={readOnly || !focus}>
            Aşağı doldur
          </Button>
        </Tip>
        {selected.size > 0 && (
          <Button size="sm" variant="danger-ghost" icon={<Trash2 />} onClick={() => removeRows([...selected])}>
            {selected.size} satırı sil
          </Button>
        )}
        <div className="ml-auto flex items-center gap-2">
          {hiddenIssueCount > 0 && !showAdvanced && (
            <button className="flex items-center gap-1 text-xs font-semibold text-critical hover:underline" onClick={() => setShowAdvanced(true)}>
              <CircleAlert className="size-3.5" /> Gizli alanlarda {hiddenIssueCount} sorun
            </button>
          )}
          <span className="tnum text-xs text-muted">
            {rows.length} / {def.max}
          </span>
          {advancedCount > 0 && (
            <Button size="sm" variant={showAdvanced ? 'subtle' : 'ghost'} onClick={() => setShowAdvanced((v) => !v)}>
              {showAdvanced ? 'Temel alanlar' : `Tüm alanlar (+${advancedCount})`}
            </Button>
          )}
          <Menu>
            <MenuTrigger asChild>
              <Button size="icon-sm" variant="ghost" aria-label="Sütunları seç">
                <Columns3 />
              </Button>
            </MenuTrigger>
            <MenuContent className="max-h-80 overflow-y-auto">
              <MenuLabel>Görünen sütunlar</MenuLabel>
              {def.cols
                .filter((c) => (showAdvanced || !c.advanced) && c.key !== '__parent')
                .map((c) => (
                  <MenuCheck
                    key={c.key}
                    checked={!hidden.has(c.key)}
                    onChange={(v) => {
                      const n = new Set(hidden)
                      if (v) n.delete(c.key)
                      else n.add(c.key)
                      setHidden(n)
                    }}
                  >
                    {c.label}
                  </MenuCheck>
                ))}
            </MenuContent>
          </Menu>
        </div>
      </div>

      {rows.length === 0 ? (
        <div onPaste={onPaste} tabIndex={0} className="outline-none focus-visible:bg-surface-2/40">
          <EmptyState
            icon={<ClipboardPaste />}
            title={`${def.label} henüz boş`}
            description="Satır ekleyin, dosya yükleyin ya da Excel’de satırları başlıklarıyla kopyalayıp bu alana tıklayarak Ctrl+V ile yapıştırın."
            action={
              <>
                <Button size="sm" variant="primary" icon={<Plus />} onClick={() => add()} disabled={readOnly}>
                  Satır ekle
                </Button>
                <Button size="sm" icon={<ClipboardPaste />} onClick={pasteFromClipboard} disabled={readOnly}>
                  Excel’den yapıştır
                </Button>
              </>
            }
          />
        </div>
      ) : (
        <div className="overflow-x-auto" onPaste={onPaste}>
          <table className="w-full border-separate border-spacing-0 text-sm">
            <thead className="sticky top-0 z-10">
              <tr className="bg-surface-2/80 backdrop-blur">
                <th className="w-10 border-b border-line px-2 py-2 text-left">
                  <input
                    type="checkbox"
                    aria-label="Tüm satırları seç"
                    className="size-4 accent-[var(--brass)]"
                    checked={selected.size === rows.length && rows.length > 0}
                    onChange={(e) => setSelected(e.target.checked ? new Set(rows.map((_, i) => i)) : new Set())}
                  />
                </th>
                <th className="w-10 border-b border-line px-1 py-2 text-right text-[0.6875rem] font-semibold text-muted">#</th>
                {cols.map((c) => (
                  <th
                    key={c.key}
                    scope="col"
                    style={{ minWidth: c.width ?? (c.type === 'enum' ? 150 : c.type === 'bool' ? 90 : 120) }}
                    className={cn(
                      'whitespace-nowrap border-b border-line px-2 py-2 text-left text-[0.6875rem] font-bold uppercase tracking-wide text-muted',
                      c.type === 'bool' && 'text-center',
                    )}
                    title={c.hint}
                  >
                    {c.label}
                    {(c.type === 'id' || c.type === 'reqref' || c.type === 'date' || c.type === 'money' || c.explicit) && (
                      <span className="ml-0.5 text-brass" aria-label="zorunlu">
                        *
                      </span>
                    )}
                  </th>
                ))}
                <th className="w-10 border-b border-line" />
              </tr>
            </thead>
            <tbody>
              {rows.map((r, ri) => {
                const rid = String(r.id ?? '')
                const isSel = selectedId && rid === selectedId
                const isHl = highlight?.has(rid)
                return (
                  <tr
                    key={ri}
                    className={cn(
                      'group [content-visibility:auto]',
                      isSel ? 'bg-brass-soft/70' : isHl ? 'bg-info-soft/60' : 'hover:bg-surface-2/50',
                    )}
                    onFocusCapture={() => onSelectRow?.(rid || null)}
                  >
                    <td className="border-b border-line px-2">
                      <input
                        type="checkbox"
                        aria-label={`Satır ${ri + 1} seç`}
                        className="size-4 accent-[var(--brass)]"
                        checked={selected.has(ri)}
                        onChange={(e) => {
                          const n = new Set(selected)
                          if (e.target.checked) n.add(ri)
                          else n.delete(ri)
                          setSelected(n)
                        }}
                      />
                    </td>
                    <td className="tnum border-b border-line px-1 text-right text-[0.6875rem] text-muted">
                      <span className="inline-flex items-center gap-1">
                        {rowIssues.get(ri) ? <span className="size-1.5 rounded-full bg-critical" title={`${rowIssues.get(ri)} sorun`} /> : null}
                        {ri + 1}
                      </span>
                    </td>
                    {cols.map((c) => {
                      const k = `${ri}:${c.key}`
                      return (
                        <td
                          key={c.key}
                          className={cn('border-b border-line px-0.5 py-1', changed?.has(k) && 'bg-warning-soft/70')}
                        >
                          <MemoCell
                            col={c}
                            value={r[c.key]}
                            onChange={(v) => setCell(ri, c.key, v)}
                            onFocus={() => setFocus({ row: ri, key: c.key })}
                            issue={issueMap.get(k)}
                            listId={c.refTable ? `ids-${c.refTable}` : undefined}
                            readOnly={readOnly}
                          />
                        </td>
                      )
                    })}
                    <td className="border-b border-line px-1">
                      <Menu>
                        <MenuTrigger asChild>
                          <Button size="icon-sm" variant="ghost" aria-label={`Satır ${ri + 1} işlemleri`} className="opacity-60 group-hover:opacity-100">
                            <MoreHorizontal />
                          </Button>
                        </MenuTrigger>
                        <MenuContent>
                          <MenuItem icon={<PanelRightOpen />} onSelect={() => setSheetRow(ri)}>
                            Tüm alanlarla düzenle
                          </MenuItem>
                          <MenuItem icon={<CopyPlus />} onSelect={() => duplicate(ri)} disabled={readOnly}>
                            Satırı çoğalt
                          </MenuItem>
                          <MenuItem
                            icon={<Eraser />}
                            onSelect={() => {
                              const next = rows.slice()
                              next[ri] = { ...blankRow(def, ri, parentId), id: r.id, __parent: r.__parent }
                              onChange(next)
                            }}
                            disabled={readOnly}
                          >
                            Alanları temizle
                          </MenuItem>
                          <MenuSep />
                          <MenuItem icon={<Trash2 />} danger onSelect={() => removeRows([ri])} disabled={readOnly}>
                            Satırı sil
                          </MenuItem>
                        </MenuContent>
                      </Menu>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {Object.entries(refIds).map(([t, ids]) => (
        <datalist key={t} id={`ids-${t}`}>
          {ids.slice(0, 400).map((id) => (
            <option key={id} value={id} />
          ))}
        </datalist>
      ))}

      <Sheet
        open={sheetRow !== null}
        onOpenChange={(o) => !o && setSheetRow(null)}
        title={`${def.singular} · ${sheetRow !== null ? String(rows[sheetRow]?.id ?? sheetRow + 1) : ''}`}
        description="Tüm alanlar. Değişiklikler tabloya anında yansır."
      >
        {sheetRow !== null && rows[sheetRow] && (
          <div className="grid gap-4 sm:grid-cols-2">
            {def.cols
              .filter((c) => !(parentId && c.key === '__parent'))
              .map((c) => (
                <Field key={c.key} label={c.label} hint={c.hint} error={issueMap.get(`${sheetRow}:${c.key}`)} className={c.type === 'text' ? 'sm:col-span-2' : ''}>
                  <div className={cn('rounded-md border border-line-strong', c.type === 'bool' && 'w-fit border-none')}>
                    <Cell
                      col={c}
                      value={rows[sheetRow][c.key]}
                      onChange={(v) => setCell(sheetRow, c.key, v)}
                      onFocus={() => setFocus({ row: sheetRow, key: c.key })}
                      issue={issueMap.get(`${sheetRow}:${c.key}`)}
                      listId={c.refTable ? `ids-${c.refTable}` : undefined}
                      readOnly={readOnly}
                    />
                  </div>
                </Field>
              ))}
          </div>
        )}
      </Sheet>
    </div>
  )
}
