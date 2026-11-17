# 2B — Writing, autosave and recovery

Issue [#11](https://github.com/ver1812/personal-notes-demo/issues/11) tracks 2B only. Folders/trash lifecycle and guest demo remain later increments. Execution evidence and review will be recorded here before merge.

## Behavior

The workspace lists, creates, opens and searches private notes. A narrow Tiptap toolbar supports the already validated 2A document schema. A draft controller owns the in-memory title/content separately from query-cache responses. Autosave debounces 800 ms, permits one request in flight, coalesces subsequent edits, and advances the strong ETag without replacing newer text. Search queries have separate cache keys and consume abort signals.

Navigation and sign-out flush pending edits. Failed saves retain the editor with Retry, copy, stay or explicit discard controls. Conflicts stop automatic retries and offer copy or confirmed saved-version reload, including at the 25-note quota. Session/account changes stop saving and retain unsaved text for copy/discard before continuing; drafts never migrate to another note/account. Reloading/discarding and sign-out do not write drafts to browser storage. Browser crashes can still lose unsaved changes.

## Dependency review — 17 November 2026

The npm audit database began reporting [GHSA-fc5q-39xc-vjpf](https://github.com/advisories/GHSA-fc5q-39xc-vjpf), a high-severity ReDoS in picomatch through 4.0.7; no patched release is published and the registry's latest is 4.0.7. Its effect propagates to six build/test packages (picomatch, fdir, tinyglobby, Vite, its React plugin and Vitest).

This is accepted only in development/build/test dependencies: the application serves a compiled SPA from Python, does not run a Node server in production and does not pass note/search/user data to glob matching. Build/test glob inputs come from trusted repository configuration; running an untrusted repository's tooling already runs its code. The runtime image contains no node_modules. Production dependency auditing reports zero advisories.

`node ../scripts/audit_frontend.mjs` runs both production and full audits, requires successful valid audit responses, rejects any production advisory, and allows only this exact advisory within the six known dev-only tool paths. A new/different advisory, production dependency path or critical severity fails. Classifier tests cover the exception boundaries. This does not claim the upstream vulnerability is fixed; remove the exception and update the lockfile when a patched version is published. No downgrade or blanket audit suppression is used.
