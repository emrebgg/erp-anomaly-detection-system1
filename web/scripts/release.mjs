import { execSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { join, relative, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

const WEB = fileURLToPath(new URL('..', import.meta.url))
const ROOT = join(WEB, '..')
const LIC = join(ROOT, 'licenses', 'web')
const MANIFEST = join(ROOT, 'manifest.json')

const tree = JSON.parse(execSync('npm ls --omit=dev --all --json', { cwd: WEB, encoding: 'utf8', maxBuffer: 64 << 20 }))
const packages = new Map()
const walk = (deps = {}) => {
  for (const [name, info] of Object.entries(deps)) {
    if (!packages.has(name) && info.path) packages.set(name, info.path)
    walk(info.dependencies)
  }
}
walk(tree.dependencies)
if (!packages.size) {
  const add = (deps = {}) => {
    for (const [name, info] of Object.entries(deps)) {
      if (!packages.has(name)) packages.set(name, join(WEB, 'node_modules', name))
      add(info.dependencies)
    }
  }
  add(tree.dependencies)
}

rmSync(LIC, { recursive: true, force: true })
let copied = 0
const missing = []
for (const [name, dir] of [...packages].sort()) {
  if (!existsSync(dir)) continue
  const files = existsSync(dir) ? readdirSync(dir).filter((f) => /^(licen[cs]e|copying|notice)/i.test(f)) : []
  if (!files.length) {
    const pj = join(dir, 'package.json')
    if (!existsSync(pj)) {
      missing.push(name)
      continue
    }
    const meta = JSON.parse(readFileSync(pj, 'utf8'))
    const target = join(LIC, ...name.split('/'))
    mkdirSync(target, { recursive: true })
    const repo = typeof meta.repository === 'string' ? meta.repository : meta.repository?.url
    const author = typeof meta.author === 'string' ? meta.author : meta.author?.name
    writeFileSync(
      join(target, 'LICENSE'),
      [`${meta.name}@${meta.version}`, `License: ${meta.license ?? (meta.licenses ?? []).map((l) => l.type ?? l).join(', ')}`, author && `Author: ${author}`, repo && `Source: ${repo}`, '', 'The package ships no separate licence file; this declaration is taken from its package.json.']
        .filter((l) => l !== undefined && l !== null && l !== false)
        .join('\n') + '\n',
    )
    copied++
    continue
  }
  const target = join(LIC, ...name.split('/'))
  mkdirSync(target, { recursive: true })
  for (const f of files) cpSync(join(dir, f), join(target, f.toUpperCase().startsWith('NOTICE') ? 'NOTICE' : f.replace(/\.(md|txt)$/i, '').toUpperCase() === 'LICENCE' ? 'LICENSE' : f))
  copied++
}

const list = (dir) =>
  readdirSync(dir).flatMap((f) => {
    const p = join(dir, f)
    return statSync(p).isDirectory() ? list(p) : [p]
  })
const sha = (p) => createHash('sha256').update(readFileSync(p)).digest('hex')
const manifest = JSON.parse(readFileSync(MANIFEST, 'utf8'))
for (const k of Object.keys(manifest.files)) if (k.startsWith('web/') || k.startsWith('licenses/web/')) delete manifest.files[k]
for (const p of [...list(join(WEB, 'dist')), ...list(LIC)]) manifest.files[relative(ROOT, p).split(sep).join('/')] = sha(p)
for (const k of Object.keys(manifest.files)) if (!k.includes('/') && existsSync(join(ROOT, k))) manifest.files[k] = sha(join(ROOT, k))
const cmp = (a, b) => {
  const x = a.toLowerCase().split('/')
  const y = b.toLowerCase().split('/')
  for (let i = 0; i < Math.min(x.length, y.length); i++) if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1
  return x.length - y.length
}
manifest.files = Object.fromEntries(Object.entries(manifest.files).sort(([a], [b]) => cmp(a, b)))
writeFileSync(MANIFEST, JSON.stringify(manifest, null, 2) + '\n')

console.log(`Lisans: ${copied} paket kopyalandı${missing.length ? `; lisans dosyası bulunamayan: ${missing.join(', ')}` : ''}.`)
console.log(`Manifest: ${Object.keys(manifest.files).length} dosya.`)
