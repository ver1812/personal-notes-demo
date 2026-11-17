// Keep production auditing strict. Review exactly one unpatched build/test-only advisory.
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';

export const knownAdvisory = 'https://github.com/advisories/GHSA-fc5q-39xc-vjpf';
export function reviewAudit(report, lock) {
  const vulnerabilities = report.vulnerabilities ?? {};
  const reviewedTools = new Set(['@vitejs/plugin-react', 'fdir', 'picomatch', 'tinyglobby', 'vite', 'vitest']);
  if (Object.keys(vulnerabilities).some(name => !reviewedTools.has(name))) return false;
  const severe = Object.values(vulnerabilities).filter(item => ['high', 'critical'].includes(item.severity));
  for (const item of severe) {
    if (item.severity === 'critical' || !item.nodes?.length || item.nodes.some(path => lock.packages?.[path]?.dev !== true)) return false;
    for (const via of item.via ?? []) {
      if (typeof via === 'string') {
        if (!vulnerabilities[via]) return false;
      } else if (via.url !== knownAdvisory) return false;
    }
  }
  // Also inspect lower severity entries: an indirect graph must not hide a new advisory.
  const advisories = Object.values(vulnerabilities).flatMap(item => item.via ?? []).filter(via => typeof via !== 'string');
  return (Object.keys(vulnerabilities).length === 0 || advisories.length > 0) && advisories.every(via => via.url === knownAdvisory);
}

function audit(args) {
  // Use this Node installation's bundled npm, never a workspace-controlled PATH entry.
  const npmCli = resolve(dirname(process.execPath), '../lib/node_modules/npm/bin/npm-cli.js');
  const result = spawnSync(process.execPath, [npmCli, 'audit', ...args, '--json'], { encoding: 'utf8', timeout: 120000 });
  if (result.error || ![0, 1].includes(result.status)) throw new Error('Dependency audit could not complete.');
  const report = JSON.parse(result.stdout);
  if (report.error || !report.metadata || !report.vulnerabilities) throw new Error('Invalid dependency audit response.');
  return report;
}
export function main() {
  const production = audit(['--omit=dev']);
  if (Object.keys(production.vulnerabilities).length) throw new Error('Production dependency advisory found; inspect npm audit --omit=dev.');
  const full = audit([]);
  const lock = JSON.parse(readFileSync('package-lock.json', 'utf8'));
  if (!reviewAudit(full, lock)) throw new Error('Unreviewed dependency advisory found; inspect npm audit.');
  console.log('PASS production dependency audit: zero advisories.');
  console.log(Object.keys(full.vulnerabilities).length ? `REVIEWED development-only advisory: ${knownAdvisory}. No patch is published; see docs/verification/2b/README.md.` : 'PASS development dependency audit: zero advisories.');
}
if (process.argv[1]?.endsWith('/audit_frontend.mjs')) main();
