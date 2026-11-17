# 2B — Writing, autosave and recovery

Issue [#11](https://github.com/ver1812/personal-notes-demo/issues/11) tracks 2B only. Folders/trash lifecycle and guest demo remain later increments. Implementation review and executed local, CI and hosted evidence are recorded below. PR #12 records workflow closure.

## Behavior

The workspace lists, creates, opens and searches private notes. A narrow Tiptap toolbar supports the already validated 2A document schema. A draft controller owns the in-memory title/content separately from query-cache responses. Autosave debounces 800 ms, permits one request in flight, coalesces subsequent edits, and advances the strong ETag without replacing newer text. Search queries have separate cache keys and consume abort signals.

Navigation and sign-out flush pending edits. Failed saves retain the editor with Retry, copy, stay or explicit discard controls. Conflicts stop automatic retries and offer copy or confirmed saved-version reload, including at the 25-note quota. Session/account changes stop saving and retain unsaved text for copy/discard before continuing; drafts never migrate to another note/account. Reloading/discarding and sign-out do not write drafts to browser storage. Browser crashes can still lose unsaved changes.

## Dependency review — 17 November 2026

The npm audit database began reporting [GHSA-fc5q-39xc-vjpf](https://github.com/advisories/GHSA-fc5q-39xc-vjpf), a high-severity ReDoS in picomatch through 4.0.7; no patched release is published and the registry's latest is 4.0.7. Its effect propagates to six build/test packages (picomatch, fdir, tinyglobby, Vite, its React plugin and Vitest).

This is accepted only in development/build/test dependencies: the application serves a compiled SPA from Python, does not run a Node server in production and does not pass note/search/user data to glob matching. Build/test glob inputs come from trusted repository configuration; running an untrusted repository's tooling already runs its code. The runtime image contains no node_modules. Production dependency auditing reports zero advisories.

`node ../scripts/audit_frontend.mjs` runs both production and full audits, requires successful valid audit responses, rejects any production advisory, and allows only this exact advisory within the six known dev-only tool paths. A new/different advisory, production dependency path or critical severity fails. Classifier tests cover the exception boundaries. This does not claim the upstream vulnerability is fixed; remove the exception and update the lockfile when a patched version is published. No downgrade or blanket audit suppression is used.


## Executed verification

On 17 November 2026:

- 55 backend regressions passed on target Python 3.13/Postgres 17 in the isolated `notes-2b` Compose project. The separate 2A API journey passed, including ownership/content/precondition/race checks and cleanup of both generated accounts.
- 35 shared-schema/editor tests passed on Node 24.22.3. TypeScript and production build passed.
- 18 Vitest tests passed: 11 draft/controller timing, acknowledgement, navigation, refetch, conflict and session tests; four transport/validation tests (strong tags, explicit create JSON, CSRF refresh, unsupported content); three scoped advisory-review tests. Ruff lint/format passed.
- Both initial CI runs passed all repository jobs at `dbc2f09`: [PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/44141430248) and [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/44141362590). Each ran six Chromium browser journeys on a new disposable Compose database, verified account cleanup, and removed its temporary stack/volume.
- The six journeys proved formatted writing/reload/body search; opening without unintended PATCH; delayed save → navigation → Stay; save failure with retained text and navigation retry; two-tab conflict at 25 notes with copy/cancelled discard/confirmed reload of the winner; narrow-pane Back flush/no horizontal overflow; and session-loss copy before sign-in.
- Screenshots from the passing PR run were visually inspected at 1440×900 and 390×844 (full-page captures). [Desktop](desktop.png) and [mobile](mobile.png) contain only fictional disposable test data.
- Independent review: [two corrected P2 findings and no remaining material issue](review.md).

SonarCloud separately flagged dynamic installer invocation and PATH lookup on the initial head. The browser image now invokes the installed, locked Playwright CLI directly; the audit runner invokes npm bundled with the current absolute Node executable, without PATH lookup. SonarCloud passed on `f991b02`; both current CI runs repeat all five repository jobs.

Repeat the clean browser acceptance with `python3 scripts/writing_check.py`. Docker is the only host prerequisite. To target an explicitly selected hosted origin, pass its HTTPS origin as the sole argument; that consumes one normal signup slot and deletes the generated account and its notes. No administrative setup or throttle reset occurs.

The six browser journeys were also executed locally against the separate `notes-2b` stack and passed (13.3 seconds), including account cleanup. The runtime source behavior matches the reviewed candidate; the extra final commit adds four transport tests, executable-path hardening and explicit braces in the navigation handler.


## Hosted acceptance — 17 November 2026

Reviewed source `f991b0286dda4f6b593ae23d7cce223c75a65f57` reached Live on Render Free in deployment `dep-dbu9g7dbedkc7396o1jg` (observed by 18:10 UTC). The specific-commit deployment kept the source branch **main** and automatic deployment **Off**, both reverified in the dashboard. No billing, credential, quota or provider access settings changed. The temporary browser-control problem was resolved by reconnecting the browser surface; no owner action was needed.

All six Chromium journeys passed against `https://personal-notes-demo.onrender.com` in **37.1 seconds**, with one normal signup and 25 real notes for quota/conflict coverage. Authenticated account deletion succeeded afterward and cascaded its notes. Network-failure/session-loss responses were simulated by the browser test only; real server authentication, persistence, strong revisions and conflict responses were exercised. No throttle reset or admin fixture was used.

Real-origin health, compiled SPA assets, API/missing asset/admin 404s, HTTPS security headers, spoofed forwarding-header handling and HTTP→HTTPS redirect checks passed with certificate validation enabled. The compiled assets were `index-BlhEIDrh.js` and `index-CcdXsei6.css`.

Both candidate CI runs passed all five jobs on `f991b02`: [PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/44142851588), [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/44142843362). SonarCloud passed without suppressing a finding or changing its gate. A final documentation-only commit records this acceptance; it does not change deployed runtime code.

The existing proxy limitation remains: Brotli-capable browsers receive strong ETags and pass hosted acceptance; identity/gzip-only clients can receive weakened tags and cannot save with those weak tags. Strict If-Match semantics are unchanged. Browser crashes can lose in-memory unsaved drafts.
