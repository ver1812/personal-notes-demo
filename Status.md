# Project status and restart instructions

Updated: 24 November 2026. Verify live Git/CI state before new work.

## Current milestone

**3A implementation, independent review and local/CI acceptance are complete. Hosted acceptance and PR closure are pending.**

- [Issue #13](https://github.com/ver1812/personal-notes-demo/issues/13) and [PR #14](https://github.com/ver1812/personal-notes-demo/pull/14) track 3A on `codex/13-organise-notes`. Reuse them when resuming.
- The reviewed application candidate is `3ed5abe7f842fff40fb84ff22ee6448333a3cb0d`. Both [PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/45427472470) and [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/45427455600) passed. [3A evidence](docs/verification/3a/README.md) records the local checks and review findings.
- Deploy the specific candidate commit to the existing Render Free service. The public site returned the 2B assets in the pre-deploy check. Firefox automation did not reach the dashboard, so the owner was asked to trigger the manual deployment. Verify the live build and run hosted HTTPS acceptance before merging #14 and starting any later increment.

## Last accepted milestone — 2B

- Repository: private `ver1812/personal-notes-demo`. Read [guidance](guidance.md), then [implementation plan](plan/plan.md).
- [PR #12](https://github.com/ver1812/personal-notes-demo/pull/12) merged at `8c2a5bd` and closed [issue #11](https://github.com/ver1812/personal-notes-demo/issues/11). [Main CI](https://github.com/ver1812/personal-notes-demo/actions/runs/44145952829) passed.
- Reviewed application candidate: `f991b0286dda4f6b593ae23d7cce223c75a65f57`. Both [PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/44142851588) and [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/44142843362) passed all five jobs; SonarCloud passed. Later changes record evidence only. Check latest final-head/main CI via the PR and [workflow runs](https://github.com/ver1812/personal-notes-demo/actions).
- 1A/1B/1C/2A are merged; predecessor [PR #10](https://github.com/ver1812/personal-notes-demo/pull/10) merged as `58087e3674f5dc55dcec066ca71b9d120e681e30`.

## What 2B now does

The browser supports notes list → create/open → edit with the restricted Tiptap toolbar and title/body search. It distinguishes loading, empty and no matches. Query responses cannot replace the in-memory draft. Autosave debounces about 800 ms, permits one request in flight, coalesces later edits and advances the exact strong ETag without replacing newer typing.

Navigation, mobile Back and sign-out flush pending saves. Failures retain the draft with retry/stay/explicit discard. Conflicts stop automatic saving and offer Copy my text or confirmed Reload saved version, even at 25-note quota. Session/account changes preserve dirty text for copy/discard before continuing; it is never replayed into a different account. Drafts are not persisted in browser storage. Browser crashes can still lose unsaved text. Folders, Trash lifecycle and guest demo remain later increments.

## Verification and review

- 55 backend regressions on Python 3.13/Postgres 17; 35 editor/schema tests on Node 24; 18 Vitest draft/transport/advisory-boundary tests; three existing response-transport tests. TypeScript/build and Ruff checks passed.
- Both initial and final candidate CI runs passed all repository jobs, including clean Compose account/notes persistence, production runtime/database TLS and six Chromium writing/recovery journeys with disposable-account and temporary-stack cleanup.
- All six browser journeys also passed locally (13.3 seconds) and on actual hosted HTTPS (37.1 seconds). They include formatted persistence/search, opening without unintended PATCH, delayed-save Stay cancellation, failed-save retry/navigation, two-tab conflict at 25 notes with copy/confirmed reload, narrow layout/Back flush and session-loss copying.
- Authenticated deletion of the hosted generated account succeeded and cascaded its 25 notes. No production quota reset or administrative fixture was used. Real-origin HTTPS route/assets/security-header checks passed.
- A separate read-only reviewer found two P2 issues (editability emitted writes; stale navigation after Stay); the primary agent fixed them and their browser regressions passed. Final targeted review found no remaining material issue. This is AI review, not a professional security audit. All implementation was done by the primary agent.
- [2B evidence and captures](docs/verification/2b/README.md), [independent review](docs/verification/2b/review.md), [2A evidence](docs/verification/2a/README.md).

## Hosted state and limitations

- Origin: <https://personal-notes-demo.onrender.com>. Render service `srv-dbt2jegae00c739fu7u0` remains **Free**; Neon remains Free. Do not add payment methods or upgrade resources.
- Actual accepted live source: `f991b0286dda4f6b593ae23d7cce223c75a65f57`, deployment `dep-dbu9g7dbedkc7396o1jg`, observed Live by 18:10 UTC on 17 November. A manual specific-commit deployment kept Render's source branch **main** and automatic deployment **Off**, both verified. Documentation-only closure changes do not require redeployment.
- Browser-control access temporarily failed in Firefox/Chrome; reconnecting restored the existing signed-in Firefox dashboard. No owner action, new login, credential or access change was needed. Render connector was unavailable; GitHub CLI handled repository operations because connector reads returned 404.
- Brotli-capable browsers receive strong ETags and passed hosted acceptance. Identity/gzip-only clients can still receive proxy-weakened tags and cannot save with those weak tags. Do not strip `W/` or relax If-Match.
- Production npm audit reports zero advisories. One unpatched **development-only** picomatch advisory is explicitly reviewed; the scoped gate rejects other advisories, critical severity or production exposure. The runtime contains no Node/glob execution. See evidence for the exact boundary and follow-up when upstream publishes a patch. Do not call that upstream issue fixed.
- The separate SonarQubeCloud GitHub app analyses this repository automatically. The owner suspects it was included via broad app access from another project; account-wide access was not changed. Its quality gate passed after direct installed-executable invocation replaced dynamic installation/PATH lookup.

## Try it locally

```sh
docker compose up --build --wait
```

Open <http://localhost:8000>, create an account and a fictional note, format it, wait for Saved and reload. Open the same note in two tabs to test conflict recovery.

For the isolated reproducible browser journey (Docker only):

```sh
python3 scripts/writing_check.py
```

It creates and removes a unique disposable Compose database, checks real signup/writing/recovery and deletes its account. The ordinary local database is untouched. API-only checks remain `python3 scripts/exit_check.py --notes`. Hosted repetition takes one normal signup slot and is unnecessary for the completed acceptance; pass the HTTPS origin to writing_check.py only when a new deployment needs verification.

## Resume rules and remaining increments

“Start <ID>” authorizes only that increment and its established issue → branch → implementation → verification → independent review → evidence → merge/issue closure/branch cleanup workflow. Verify the predecessor PR is merged first. Create a new issue and `codex/` branch from updated main, or resume existing work. Keep the repository private and hosting Free; do not reset quotas, change billing or grant access.

| Increment | Deliverable |
| --- | --- |
| 3A | Folders, move/unfile, Trash, restore and permanent deletion |
| 3B | Isolated one-click guest demo and expiry/cleanup journeys |
| 3C | Desktop/mobile polish, keyboard accessibility and browser rehearsals |
| 4A | Final security checks, threat model and independent assessment |
| 4B | Final deployment, reviewer handoff and v0.1.0 release |
