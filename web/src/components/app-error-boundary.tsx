import { Component, createRef, type ReactNode } from 'react'
import { FileSearch, RotateCcw } from 'lucide-react'
import { Button } from '@/components/ui/button'

export class AppErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  private fallback = createRef<HTMLElement>()
  static getDerivedStateFromError() { return { failed: true } }
  componentDidCatch() { this.fallback.current?.focus() }
  render() {
    if (!this.state.failed) return this.props.children
    return <main className="local-shell grid min-h-svh place-items-center bg-background p-6 text-foreground"><section ref={this.fallback} tabIndex={-1} role="alert" className="max-w-lg space-y-5 rounded-2xl border bg-card p-7 outline-none sm:p-10"><FileSearch className="size-9 text-primary" aria-hidden="true" /><h1 className="text-2xl font-semibold tracking-tight">Çalışma alanı açılamadı.</h1><p className="text-sm leading-7 text-muted-foreground">Ekran dosyaları yüklenirken bir sorun oluştu. Uygulamayı yeniden açmayı deneyin. Sorun sürerse Durdur.cmd dosyasıyla kapatıp Baslat.cmd dosyasıyla tekrar başlatın.</p><p className="text-xs leading-6 text-muted-foreground">Kayıtlı incelemeleriniz korunur. Kaydedilmemiş çalışma yeniden açıldığında kaybolabilir.</p><Button onClick={() => window.location.reload()}><RotateCcw />Uygulamayı yeniden aç</Button></section></main>
  }
}
