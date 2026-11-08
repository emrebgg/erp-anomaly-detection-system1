import { createServer } from 'vite'
import { mkdir, writeFile } from 'node:fs/promises'
import assert from 'node:assert/strict'
import { join, resolve } from 'node:path'
const output = resolve(process.env.OUTPUT || '../output/playwright/cerno-contracts')
await mkdir(output, { recursive: true })
const base = process.env.BASE
assert(base && process.env.TEST_STORAGE_PATH, 'Set BASE and TEST_STORAGE_PATH to the isolated local service.')
const target = new URL(base)
assert(
  ['127.0.0.1', 'localhost'].includes(target.hostname) && target.port !== '8780',
  'Use an isolated local test port.',
)
const health = await (await fetch(base + '/api/operator/health')).json()
assert.equal(resolve(health.storage_path).toLowerCase(), resolve(process.env.TEST_STORAGE_PATH).toLowerCase())
const server = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
const results = []
try {
  const { MODULES } = await server.ssrLoadModule('/src/lib/modules.ts')
  const examples = await (await fetch(base + '/api/procurement-legal/examples')).json()
  for (const [module, cfg] of Object.entries(MODULES)) {
    const items =
      module === 'procurement'
        ? examples.items.filter((e) => e.id !== 'local-empty')
        : [
            {
              id: module,
              payload: await (
                await fetch(
                  base +
                    `/api/operator/${{ tender: 'tenders', contract: 'contracts', payment: 'payments', budget: 'budgets' }[module]}/example`,
                )
              ).json(),
            },
          ]
    for (const e of items) {
      const input = structuredClone(e.payload)
      input.provider = 'template'
      const rebuilt = cfg.build({ ...cfg.load(input), provider: 'template' })
      const api =
        module === 'procurement'
          ? '/api/procurement-legal/review'
          : `/api/operator/${{ tender: 'tenders', contract: 'contracts', payment: 'payments', budget: 'budgets' }[module]}/review`
      const responses = []
      for (const payload of [input, rebuilt]) {
        const r = await fetch(base + api, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        })
        responses.push({ status: r.status, body: await r.json() })
      }
      const reviewKey = cfg.reviewKey
      const fingerprint = (r) =>
        reviewKey ? (r.body[reviewKey]?.input_sha256 ?? r.body[reviewKey]?.input) : r.body.case_sha256
      const same =
        responses[0].status === 200 &&
        responses[1].status === 200 &&
        fingerprint(responses[0]) !== undefined &&
        JSON.stringify(fingerprint(responses[0])) === JSON.stringify(fingerprint(responses[1]))
      results.push({
        module,
        example: e.id,
        passed: same,
        statuses: responses.map((r) => r.status),
        ...(same ? {} : { original: responses[0].body, built: responses[1].body }),
      })
    }
  }
  await writeFile(join(output, 'contracts.json'), JSON.stringify(results, null, 2))
  console.log(
    JSON.stringify(
      results.map(({ module, example, passed, statuses }) => ({ module, example, passed, statuses })),
    ),
  )
  if (results.some((r) => !r.passed)) process.exitCode = 1
} finally {
  await server.close()
}
