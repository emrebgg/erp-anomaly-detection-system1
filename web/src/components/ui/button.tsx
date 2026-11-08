import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { LoaderCircle } from 'lucide-react'
import { cn } from '@/lib/cn'
import { Kbd } from './primitives'

export const buttonStyles = cva(
  'relative inline-flex select-none items-center justify-center gap-2 whitespace-nowrap rounded-md font-semibold transition-[background,border-color,color,box-shadow,transform] duration-200 ease-[var(--ease)] active:translate-y-px disabled:pointer-events-none disabled:opacity-45 [&_svg]:size-4 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        primary:
          'bg-ink text-bg shadow-[inset_0_1px_0_rgb(255_255_255/0.08)] hover:bg-ink-2 dark:bg-brass dark:text-brass-ink dark:hover:bg-brass-strong',
        brass: 'bg-brass text-brass-ink hover:bg-brass-strong shadow-[inset_0_1px_0_rgb(255_255_255/0.18)]',
        secondary: 'border border-line-strong bg-surface text-ink hover:border-ink/40 hover:bg-surface-2',
        ghost: 'text-ink-2 hover:bg-surface-2 hover:text-ink',
        subtle: 'bg-surface-2 text-ink hover:bg-surface-3',
        danger: 'bg-critical text-white hover:opacity-90',
        'danger-ghost': 'text-critical hover:bg-critical-soft',
        link: 'h-auto px-0 text-brass underline-offset-4 hover:underline',
        shell: 'text-shell-muted hover:bg-shell-3 hover:text-shell-ink',
      },
      size: {
        sm: 'h-8 px-3 text-[0.8125rem]',
        md: 'h-10 px-4 text-sm',
        lg: 'h-12 px-6 text-[0.9375rem]',
        icon: 'size-10',
        'icon-sm': 'size-8',
      },
    },
    defaultVariants: { variant: 'secondary', size: 'md' },
  },
)

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonStyles> {
  asChild?: boolean
  loading?: boolean
  icon?: ReactNode
  shortcut?: string
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { className, variant, size, asChild, loading, icon, shortcut, children, disabled, ...props },
  ref,
) {
  const Comp = asChild ? Slot : 'button'
  if (asChild)
    return (
      <Comp ref={ref} className={cn(buttonStyles({ variant, size }), className)} {...props}>
        {children}
      </Comp>
    )
  return (
    <button
      ref={ref}
      type={props.type ?? 'button'}
      className={cn(buttonStyles({ variant, size }), className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {loading ? <LoaderCircle className="animate-spin" aria-hidden /> : icon}
      {children}
      {shortcut && <Kbd className="ml-1 hidden opacity-70 lg:inline-flex">{shortcut}</Kbd>}
    </button>
  )
})
