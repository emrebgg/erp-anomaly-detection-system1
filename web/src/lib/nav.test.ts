import { describe, expect, it } from 'vitest'
import { normalizePath, pageTitle, routeMode } from './nav'

describe('route mode and titles', () => {
  it('puts research screens in research mode, with or without a trailing slash', () => {
    expect(routeMode('/arastirma')).toBe('research')
    expect(routeMode('/model-basarimi')).toBe('research')
    expect(routeMode('/model-basarimi/')).toBe('research')
    expect(routeMode('/degerlendirme/karsilastir')).toBe('research')
  })

  it('keeps inspection and unknown routes in inspection mode', () => {
    expect(routeMode('/')).toBe('inspection')
    expect(routeMode('/satin-alma-inceleme/')).toBe('inspection')
    expect(routeMode('/dosyalar/abc')).toBe('inspection')
    expect(routeMode('/olmayan-sayfa')).toBe('inspection')
  })

  it('names list and detail pages correctly', () => {
    expect(pageTitle('/dosyalar')).toBe('Kayıtlı dosyalar')
    expect(pageTitle('/dosyalar/')).toBe('Kayıtlı dosyalar')
    expect(pageTitle('/dosyalar/abc')).toBe('Kayıt ayrıntısı')
    expect(pageTitle('/arastirma')).toBe('Araştırma özeti')
  })

  it('normalises only trailing slashes', () => {
    expect(normalizePath('/')).toBe('/')
    expect(normalizePath('//')).toBe('/')
    expect(normalizePath('/a/b/')).toBe('/a/b')
  })
})
