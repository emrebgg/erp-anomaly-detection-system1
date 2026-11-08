import type { ReactNode } from 'react'
import * as D from '@radix-ui/react-dialog'
import * as T from '@radix-ui/react-tooltip'
import * as M from '@radix-ui/react-dropdown-menu'
import * as P from '@radix-ui/react-popover'
import * as C from '@radix-ui/react-context-menu'
import * as S from '@radix-ui/react-switch'
import * as Tb from '@radix-ui/react-tabs'
import { X, Check } from 'lucide-react'
import { cn } from '@/lib/cn'

export function Dialog({
  open,
  onOpenChange,
  title,
  description,
  children,
  footer,
  size = 'md',
  className,
}: {
  open: boolean
  onOpenChange: (o: boolean) => void
  title: ReactNode
  description?: ReactNode
  children?: ReactNode
  footer?: ReactNode
  size?: 'sm' | 'md' | 'lg' | 'xl'
  className?: string
}) {
  const w = { sm: 'max-w-md', md: 'max-w-xl', lg: 'max-w-3xl', xl: 'max-w-5xl' }[size]
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-[var(--overlay)] backdrop-blur-[2px] data-[state=open]:animate-fade" />
        <D.Content
          className={cn(
            'fixed left-1/2 top-[8vh] z-50 flex max-h-[84vh] w-[calc(100vw-2rem)] -translate-x-1/2 flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-float data-[state=open]:animate-rise',
            w,
            className,
          )}
        >
          <div className="flex items-start justify-between gap-4 border-b border-line px-6 py-4">
            <div className="min-w-0">
              <D.Title className="text-base font-bold text-ink">{title}</D.Title>
              {description ? (
                <D.Description className="mt-1 text-sm text-muted">{description}</D.Description>
              ) : (
                <D.Description className="sr-only">{typeof title === 'string' ? title : 'Pencere'}</D.Description>
              )}
            </div>
            <D.Close className="-mr-2 grid size-9 place-items-center rounded-md text-muted hover:bg-surface-2 hover:text-ink" aria-label="Kapat">
              <X className="size-4" />
            </D.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-6 py-5">{children}</div>
          {footer && <div className="flex flex-wrap items-center justify-end gap-2 border-t border-line bg-surface-2/50 px-6 py-3">{footer}</div>}
        </D.Content>
      </D.Portal>
    </D.Root>
  )
}

export function Sheet({
  open,
  onOpenChange,
  title,
  description,
  children,
  side = 'right',
  width = 'max-w-xl',
  footer,
}: {
  open: boolean
  onOpenChange: (o: boolean) => void
  title: ReactNode
  description?: ReactNode
  children?: ReactNode
  side?: 'right' | 'left'
  width?: string
  footer?: ReactNode
}) {
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-[var(--overlay)] data-[state=open]:animate-fade" />
        <D.Content
          className={cn(
            'fixed inset-y-0 z-50 flex w-full flex-col border-line bg-surface shadow-float data-[state=open]:animate-fade',
            side === 'right' ? 'right-0 border-l' : 'left-0 border-r',
            width,
          )}
        >
          <div className="flex items-start justify-between gap-4 border-b border-line px-6 py-4">
            <div className="min-w-0">
              <D.Title className="text-base font-bold text-ink">{title}</D.Title>
              {description ? (
                <D.Description className="mt-1 text-sm text-muted">{description}</D.Description>
              ) : (
                <D.Description className="sr-only">Ayrıntı paneli</D.Description>
              )}
            </div>
            <D.Close className="-mr-2 grid size-9 place-items-center rounded-md text-muted hover:bg-surface-2 hover:text-ink" aria-label="Kapat">
              <X className="size-4" />
            </D.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-6 py-5">{children}</div>
          {footer && <div className="flex flex-wrap items-center justify-end gap-2 border-t border-line px-6 py-3">{footer}</div>}
        </D.Content>
      </D.Portal>
    </D.Root>
  )
}

export function Tip({ content, children, side = 'top' }: { content: ReactNode; children: ReactNode; side?: 'top' | 'bottom' | 'left' | 'right' }) {
  if (!content) return <>{children}</>
  return (
    <T.Root delayDuration={300}>
      <T.Trigger asChild>{children}</T.Trigger>
      <T.Portal>
        <T.Content
          side={side}
          sideOffset={6}
          className="z-[60] max-w-xs rounded-md bg-ink px-2.5 py-1.5 text-xs font-medium leading-snug text-bg shadow-float data-[state=delayed-open]:animate-fade"
        >
          {content}
        </T.Content>
      </T.Portal>
    </T.Root>
  )
}
export const TooltipProvider = T.Provider

export const Menu = M.Root
export const MenuTrigger = M.Trigger
export function MenuContent({ children, align = 'end', className }: { children: ReactNode; align?: 'start' | 'end' | 'center'; className?: string }) {
  return (
    <M.Portal>
      <M.Content
        align={align}
        sideOffset={6}
        className={cn('z-[55] min-w-56 overflow-hidden rounded-lg border border-line bg-surface p-1 shadow-float data-[state=open]:animate-fade', className)}
      >
        {children}
      </M.Content>
    </M.Portal>
  )
}
const itemCls =
  'relative flex h-9 cursor-pointer select-none items-center gap-2.5 rounded-md px-2.5 text-sm text-ink-2 outline-none data-[highlighted]:bg-surface-2 data-[highlighted]:text-ink data-[disabled]:pointer-events-none data-[disabled]:opacity-40 [&_svg]:size-4 [&_svg]:text-muted'
export function MenuItem({
  children,
  onSelect,
  icon,
  shortcut,
  danger,
  disabled,
}: {
  children: ReactNode
  onSelect?: () => void
  icon?: ReactNode
  shortcut?: string
  danger?: boolean
  disabled?: boolean
}) {
  return (
    <M.Item className={cn(itemCls, danger && 'text-critical [&_svg]:text-critical')} onSelect={onSelect} disabled={disabled}>
      {icon}
      <span className="flex-1">{children}</span>
      {shortcut && <span className="font-mono text-[0.6875rem] text-muted">{shortcut}</span>}
    </M.Item>
  )
}
export function MenuCheck({ children, checked, onChange }: { children: ReactNode; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <M.CheckboxItem className={itemCls} checked={checked} onCheckedChange={(v) => onChange(!!v)} onSelect={(e) => e.preventDefault()}>
      <span className="grid size-4 place-items-center">{checked && <Check className="!text-brass" />}</span>
      <span className="flex-1">{children}</span>
    </M.CheckboxItem>
  )
}
export function MenuLabel({ children }: { children: ReactNode }) {
  return <M.Label className="eyebrow px-2.5 pb-1 pt-2">{children}</M.Label>
}
export function MenuSep() {
  return <M.Separator className="my-1 h-px bg-line" />
}

export const Popover = P.Root
export const PopoverTrigger = P.Trigger
export function PopoverContent({ children, className, align = 'end' }: { children: ReactNode; className?: string; align?: 'start' | 'end' | 'center' }) {
  return (
    <P.Portal>
      <P.Content
        align={align}
        sideOffset={8}
        className={cn('z-[55] w-80 rounded-lg border border-line bg-surface p-4 shadow-float data-[state=open]:animate-fade', className)}
      >
        {children}
      </P.Content>
    </P.Portal>
  )
}

export const ContextMenu = C.Root
export const ContextTrigger = C.Trigger
export function ContextContent({ children }: { children: ReactNode }) {
  return (
    <C.Portal>
      <C.Content className="z-[55] min-w-52 overflow-hidden rounded-lg border border-line bg-surface p-1 shadow-float">{children}</C.Content>
    </C.Portal>
  )
}
export function ContextItem({ children, onSelect, icon, danger }: { children: ReactNode; onSelect?: () => void; icon?: ReactNode; danger?: boolean }) {
  return (
    <C.Item className={cn(itemCls, danger && 'text-critical [&_svg]:text-critical')} onSelect={onSelect}>
      {icon}
      <span className="flex-1">{children}</span>
    </C.Item>
  )
}
export function ContextSep() {
  return <C.Separator className="my-1 h-px bg-line" />
}

export function Switch({
  checked,
  onChange,
  label,
  description,
  id,
  disabled,
}: {
  checked: boolean
  onChange: (v: boolean) => void
  label?: ReactNode
  description?: ReactNode
  id?: string
  disabled?: boolean
}) {
  const sw = (
    <S.Root
      id={id}
      checked={checked}
      onCheckedChange={onChange}
      disabled={disabled}
      className="relative inline-flex h-6 w-10 shrink-0 items-center rounded-full border border-line-strong bg-surface-3 transition-colors data-[state=checked]:border-brass data-[state=checked]:bg-brass disabled:opacity-50"
    >
      <S.Thumb className="block size-4.5 translate-x-0.5 rounded-full bg-surface shadow-sm transition-transform duration-200 ease-[var(--ease)] data-[state=checked]:translate-x-[1.1rem]" />
    </S.Root>
  )
  if (!label) return sw
  return (
    <label className="flex cursor-pointer items-start justify-between gap-4 py-1" htmlFor={id}>
      <span className="min-w-0">
        <span className="block text-sm font-semibold text-ink">{label}</span>
        {description && <span className="mt-0.5 block text-xs text-muted">{description}</span>}
      </span>
      {sw}
    </label>
  )
}

export const Tabs = Tb.Root
export const TabsContent = Tb.Content
export function TabsList({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <Tb.List className={cn('flex items-center gap-1 overflow-x-auto border-b border-line', className)}>{children}</Tb.List>
  )
}
export function TabsTrigger({ value, children, count }: { value: string; children: ReactNode; count?: number }) {
  return (
    <Tb.Trigger
      value={value}
      className="relative -mb-px inline-flex h-10 shrink-0 items-center gap-2 border-b-2 border-transparent px-3 text-sm font-semibold text-muted transition-colors hover:text-ink data-[state=active]:border-brass data-[state=active]:text-ink"
    >
      {children}
      {count !== undefined && (
        <span className="tnum rounded-full bg-surface-2 px-1.5 py-px text-[0.6875rem] font-bold text-ink-2">{count}</span>
      )}
    </Tb.Trigger>
  )
}

export function Segmented<T extends string>({
  value,
  onChange,
  options,
  size = 'md',
  label,
}: {
  value: T
  onChange: (v: T) => void
  options: { value: T; label: ReactNode; count?: number; icon?: ReactNode }[]
  size?: 'sm' | 'md'
  label: string
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex max-w-full flex-wrap items-center gap-0.5 rounded-lg border border-line bg-surface-2 p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            'inline-flex items-center gap-1.5 rounded-md px-2.5 font-semibold text-muted transition-all duration-200 [&_svg]:size-3.5',
            size === 'sm' ? 'h-7 text-xs' : 'h-8 text-[0.8125rem]',
            value === o.value ? 'bg-surface text-ink shadow-sm' : 'hover:text-ink',
          )}
        >
          {o.icon}
          {o.label}
          {o.count !== undefined && <span className="tnum text-[0.6875rem] opacity-70">{o.count}</span>}
        </button>
      ))}
    </div>
  )
}
