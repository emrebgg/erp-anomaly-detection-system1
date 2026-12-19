import { describe, expect, it } from 'vitest'
import { isAdminOnly, NAV, navFor, normalizePath, pageTitle, routeMode } from './nav'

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

  it('names the user start page', () => {
    expect(pageTitle('/basla')).toBe('Başlangıç')
  })

  it('filters navigation by app mode', () => {
    expect(navFor('admin')).toEqual(NAV)
    const userNav = navFor('user')
    const userRoutes = userNav.flatMap((g) => g.items.map((it) => it.to))
    expect(userNav.some((g) => g.id === 'research')).toBe(false)
    expect(userRoutes).not.toContain('/')
    expect(userRoutes).not.toContain('/baslangic')
    expect(userRoutes).toContain('/basla')
    expect(userRoutes).toContain('/erp-denetimi')
  })

  it('identifies admin-only routes accurately', () => {
    expect(isAdminOnly('/')).toBe(true)
    expect(isAdminOnly('//')).toBe(true)
    expect(isAdminOnly('/baslangic')).toBe(true)
    expect(isAdminOnly('/arastirma')).toBe(true)
    expect(isAdminOnly('/model-basarimi/')).toBe(true)
    expect(isAdminOnly('/degerlendirme/karsilastir')).toBe(true)
    expect(isAdminOnly('/basla')).toBe(false)
    expect(isAdminOnly('/erp-denetimi')).toBe(false)
    expect(isAdminOnly('/dosyalar/abc')).toBe(false)
  })
})
