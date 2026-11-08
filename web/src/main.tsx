import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router'
import { QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'sonner'
import { TooltipProvider } from '@/components/ui/overlay'
import { queryClient } from '@/lib/queries'
import { router } from '@/app/router'
import { usePrefs } from '@/stores/prefs'
import './styles/index.css'

function ThemedToaster() {
  const theme = usePrefs((s) => s.theme)
  return (
    <Toaster
      theme={theme}
      position="bottom-right"
      offset={{ bottom: 88, right: 24 }}
      mobileOffset={{ bottom: 96 }}
      closeButton
      richColors={false}
      toastOptions={{
        classNames: {
          toast: '!rounded-lg !border !border-line !bg-surface !text-ink !shadow-float !font-sans',
          description: '!text-muted',
          actionButton: '!bg-ink !text-bg dark:!bg-brass dark:!text-brass-ink !font-semibold',
          cancelButton: '!bg-surface-2 !text-ink',
        },
      }}
    />
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <TooltipProvider delayDuration={300}>
        <RouterProvider router={router} />
        <ThemedToaster />
      </TooltipProvider>
    </QueryClientProvider>
  </StrictMode>,
)
