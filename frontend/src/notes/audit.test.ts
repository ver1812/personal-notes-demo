import { describe, expect, it } from 'vitest'
// @ts-expect-error The audit classifier is shared with the Node CLI.
import { reviewAudit, knownAdvisory } from '../../../scripts/audit_frontend.mjs'
const report = (url = knownAdvisory) => ({ vulnerabilities: {
  vite: { severity: 'high', nodes: ['node_modules/vite'], via: ['picomatch'] },
  picomatch: { severity: 'high', nodes: ['node_modules/picomatch'], via: [{ url }] },
} })
const lock = { packages: { 'node_modules/vite': { dev: true }, 'node_modules/picomatch': { dev: true } } }
describe('scoped development advisory review', () => {
  it('recognizes only the reviewed development graph', () => expect(reviewAudit(report(), lock)).toBe(true))
  it('rejects a production dependency with the same advisory', () => expect(reviewAudit(report(), { packages: { ...lock.packages, 'node_modules/picomatch': {} } })).toBe(false))
  it('rejects a different advisory or critical severity', () => {
    expect(reviewAudit(report('https://example.test/new-advisory'), lock)).toBe(false)
    const critical = report(); critical.vulnerabilities.picomatch.severity = 'critical'
    expect(reviewAudit(critical, lock)).toBe(false)
  })
})
