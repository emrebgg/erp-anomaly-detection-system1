import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, downloadFilename } from './client'

afterEach(() => vi.unstubAllGlobals())

describe('download filenames', () => {
  it('keeps percent signs in ordinary filenames and prefers UTF-8 names', () => {
    expect(downloadFilename('attachment; filename="50%-rapor.json"')).toBe('50%-rapor.json')
    expect(downloadFilename("attachment; filename=report.json; filename*=UTF-8''%C3%B6deme.json")).toBe('ödeme.json')
    expect(downloadFilename('attachment; filename="a;b.json"')).toBe('a;b.json')
  })
  it('falls back safely when an optional encoded filename is malformed', () => {
    expect(downloadFilename("attachment; filename*=UTF-8''bad%ZZ.json; filename=backup.json")).toBe('backup.json')
    expect(downloadFilename("attachment; filename*=UTF-8''bad%ZZ.json")).toBeNull()
    expect(downloadFilename('attachment')).toBeNull()
  })
})

describe('API error feedback', () => {
  it('shows field locations from standard validation responses', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: [
      { loc: ['body', 'records', 0, 'amount'], msg: 'Geçerli tutar girin.', input: 'sensitive' },
    ] }), { status: 422, headers: { 'Content-Type': 'application/json' } })))
    const error = await api.post('/api/example', {}).catch((e: ApiError) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).issues).toEqual([{ field: 'records.0.amount', message: 'Geçerli tutar girin.' }])
    expect((error as ApiError).message).toContain('Veri alanları')
  })
  it('still returns the downloaded data with malformed filename metadata', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('saved-data', {
      headers: { 'Content-Disposition': "attachment; filename*=UTF-8''bad%ZZ" },
    })))
    const result = await api.blob('/api/backup')
    expect(await result.blob.text()).toBe('saved-data')
    expect(result.filename).toBeNull()
  })
})
