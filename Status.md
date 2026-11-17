# Project status and restart instructions

Updated: 17 November 2026. Always verify live Git/CI state before new work.

## Completed increments

**1A, 1B, 1C and 2A are merged. 2B is in progress; do not start 3A.**

## Active 2B work

- Issue [#11](https://github.com/ver1812/personal-notes-demo/issues/11), branch `codex/11-writing-autosave`. Resume existing work; do not create duplicates.
- Primary agent implemented the working editor/search/list flows, in-memory autosave controller, navigation/retry/conflict/session recovery and browser tests. No implementation was delegated.
- Local 55 backend tests, 35 editor tests, TypeScript/build, 18 writing/transport/advisory tests passed. The unchanged 2A API acceptance passed against the separate local stack.
- Independent read-only review found two P2 issues (unintended saves from editability updates; stale navigation after Stay). Both are corrected and have browser regressions. All six Chromium journeys passed in both initial CI runs, including both reviewer regressions and disposable-account cleanup. Final quality-gate hardening, hosted acceptance, deployment and merge remain pending.
- One unpatched development-only picomatch advisory is explicitly reviewed in `docs/verification/2b/README.md`; production auditing remains strict and reports zero advisories. No blanket audit suppression.
- Local iterative stack: Compose project `notes-2b`, loopback port 18002. It is disposable and distinct from the ordinary Compose app on port 8000. Clean it up after final browser verification.

The completed 2A record follows.

- Repository: private `ver1812/personal-notes-demo`. Source of truth: [guidance](guidance.md), then [implementation plan](plan/plan.md).
- [2A PR #10](https://github.com/ver1812/personal-notes-demo/pull/10) merged at 16:28:36 UTC on 17 November 2026 as `58087e3674f5dc55dcec066ca71b9d120e681e30`. [Issue #9](https://github.com/ver1812/personal-notes-demo/issues/9) closed automatically.
- Final reviewed feature head: `58b108af24df2091dfd80dffcc8e9c6d2f512f3a`. Both push and PR CI passed, including backend/frontend/secret checks, account/runtime checks and the clean-stack notes persistence/concurrency exit check. [PR CI run](https://github.com/ver1812/personal-notes-demo/actions/runs/44125695391). SonarCloud also passed; no check was suppressed.
- The merged `codex/9-private-notes` branch was deleted locally and remotely. Local main was fast-forwarded to the merge. This documentation-only closure records the observed result. [Main merge CI passed](https://github.com/ver1812/personal-notes-demo/actions/runs/44126198642) on `58087e3`, including all four repository jobs. The separate Sonar main check completed neutral; the final PR quality gate passed. Recheck latest CI if new commits are added.

## 2A verification and supported behavior

2A supplies owned create/list/detail/PATCH, bounded editor JSON validation and derived search/preview text, owner-scoped search, serialized quota admission, session revalidation and strong ETag conditional saves. Folder relationships/trash lifecycle remain 3A. The editor schema is shared with the client, but the browser workspace still shows placeholders; editor UI and autosave remain 2B.

- 55 backend tests on Python 3.13/Postgres 17; 35 editor tests on Node 24; TypeScript/build/audit and Ruff checks passed. Three transport tests include a real Brotli round trip. Final CI reran the configured suites.
- The existing independent implementation review fixed oversized JSON integer decoding and numeric URL-host discrepancies and found no remaining material issue. The small completion diff received a separate read-only check with no material finding. These are AI reviews, not professional security audits.
- **Hosted Brotli acceptance passed in full on 17 November 2026:** two real accounts, formatted-note persistence with strong tags, summaries/body search, cross-account isolation, invalid content rejected without mutation, missing If-Match 428, concurrent saves exactly one 200/one 412 and persisted winner, and authenticated deletion of both generated accounts with cascading notes. No quota bypass or administrative fixture was used.
- Read-only HTTPS checks passed for health, SPA, assets, API/missing asset/admin 404s, forwarding headers and HTTP-to-HTTPS redirect with certificate validation enabled.
- See [2A evidence and interfaces](docs/verification/2a/README.md) and [independent implementation review](docs/verification/2a/review.md).

## Hosted configuration and known limitation

- Origin: <https://personal-notes-demo.onrender.com>. Render service `srv-dbt2jegae00c739fu7u0` remains **Free**; Neon remains Free. Do not add payment methods or upgrade resources.
- Actual accepted live application source: `68253470f1da0464a9b1343f6fcf628458ac52bc`, Render deployment `dep-dbtl6igae00c73e8o69g`, originally Live at 19:03:12 UTC on 16 November and reconfirmed Live on 17 November. Later commits update checker/docs/CI and equivalent APIs in the editor module that is not mounted yet; the compiled SPA asset names remained unchanged. No redeployment was needed for the closure.
- Render's source branch was restored and verified as **main** before deleting the feature branch. Automatic deployment remains **Off**. Browser fallback used the owner's existing Firefox session; no account access or billing settings changed. Connector discovery found Render but it was not connected in this chat; GitHub connector reads returned 404, so the authenticated GitHub CLI handled repository operations.
- **Retained transport limitation:** Brotli-capable requests receive strong tags and pass hosted acceptance. Identity/gzip-only clients can receive proxy-weakened ETags and cannot save using those returned weak tags. Do not remove `W/`, relax If-Match semantics or describe universal strong-tag delivery as verified.
- The separate SonarQubeCloud GitHub app automatically analyses this repository; no checked-in Sonar workflow, branch protection or rulesets were present. The owner suspects this repository was included through overly broad app access from another project. That access was not changed. Its final findings were resolved by frozen/no-build CI installation and direct environment execution, plus two equivalent string API substitutions.

## Try 2A locally

```sh
docker compose up --build --wait
python3 scripts/notes_check.py http://localhost:8000
```

The checker demonstrates the notes API using two disposable accounts and deletes them afterward. The browser at <http://localhost:8000/workspace/notes> provides accounts/settings and placeholders. For an isolated clean-stack check: `python3 scripts/exit_check.py --notes`; the ordinary Compose database is untouched.

Hosted repetition requires pinned development dependencies and consumes two normal signup slots; no repeat is needed for this completed acceptance:

```sh
docker build --target checks -t notes-checks .
docker run --rm -v "$PWD/scripts:/app/scripts:ro" notes-checks .venv/bin/python scripts/notes_check.py https://personal-notes-demo.onrender.com --brotli
```

## Resume rules and remaining increments

“Start <ID>” authorizes only that increment and its established issue → branch → implementation → verification → review → evidence → merge/issue closure/branch cleanup workflow. Read this file, guidance and plan first. Verify the predecessor is merged; create a new issue and `codex/` branch from updated main for a new increment, or resume its existing issue/branch/PR. Keep the repository private and hosting Free; do not reset quotas or grant access. Do not start a later increment without the owner's instruction.

The primary agent handled this completion. The owner permitted one separate bounded reviewer; no implementation was delegated. Do not restart the previous agent team or repeat completed reviews on resume.

| Increment | Deliverable |
| --- | --- |
| 2B | Editor UI, autosave, save failures and two-tab conflict recovery |
| 3A | Folders, move/unfile, Trash, restore and permanent deletion |
| 3B | Isolated one-click guest demo and expiry/cleanup journeys |
| 3C | Desktop/mobile polish, keyboard accessibility and browser rehearsals |
| 4A | Final security checks, threat model and independent assessment |
| 4B | Final deployment, reviewer handoff and v0.1.0 release |
