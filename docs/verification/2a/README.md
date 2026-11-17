# 2A — Private notes API verification

Issue #9 tracks the 2A increment. This increment verifies the authenticated notes API: validated note persistence, owner scoping, small search summaries, and versioned updates. It does not implement or verify the writing interface. Editor interactions, autosave recovery, accessibility, and browser journeys remain in 2B.

## Repeat the acceptance journey

For the hosted API, use the pinned development dependencies and Brotli-capable transport (browsers negotiate Brotli):

```sh
uv run --frozen python scripts/notes_check.py https://personal-notes-demo.onrender.com --brotli
```

If uv is unavailable locally, the checks image supplies it and the pinned decoder:

```sh
docker build --target checks -t notes-checks .
docker run --rm -v "$PWD/scripts:/app/scripts:ro" notes-checks .venv/bin/python scripts/notes_check.py https://personal-notes-demo.onrender.com --brotli
```

For a local development server, use its localhost origin, for example:

```sh
python3 scripts/notes_check.py http://localhost:8000
```

The script creates two generated fictional registered accounts and removes each through the authenticated account deletion endpoint in `finally`; deleting those accounts cascades their notes. It never logs credentials, cookies, or request bodies. It does not reset signup throttles or call an unplanned note deletion endpoint. A cleanup failure is reported as such and does not prevent an attempt to delete the other account.

The checks cover formatted creation and retrieval with a strong ETag; list summaries without body content; title/body search; cross-account list, search, read, and patch isolation; rejection of a `javascript:` link and unsupported editor nodes without persistence; missing `If-Match` returning 428 without mutation; and two simultaneous writes using one ETag yielding exactly one 200 and one 412, followed by a read of the accepted value and changed ETag. Responses are expected to be JSON and `Cache-Control: no-store, no-transform`; the latter directive preserves strong revision tags through transforming proxies.

The script uses the `Browser` session/CSRF helper from `scripts/account_check.py`. It accepts HTTPS origins, or HTTP only on localhost. The live service enforces the normal signup throttle: a run consumes two registrations from the caller's available allowance. Do not reset production quota to run this check.

## Executed local results — 16 November 2026

- Target Python 3.13 / PostgreSQL 17 backend tests: 55 passed, including the prior account/runtime tests, shared editor fixtures, input limits, owner isolation, session invalidation, concurrent quota admission and same-ETag races.
- Node 24: 35 editor tests passed; TypeScript, production build and npm audit passed with zero known vulnerabilities. Tests cover JSON/HTML round trips, restricted paste and fixed safe external-link attributes. The editor is not mounted in the product yet.
- `python3 scripts/exit_check.py --notes` passed in a unique disposable Compose project: clean image build, empty-DB migrations, routes/assets, two real session/CSRF account journeys, API isolation/content/conflict assertions and database persistence after service replacement. Generated accounts were deleted through their own APIs; only the temporary project and volume were removed afterward.
- Ruff and migration drift checks passed. Raw outputs remain ignored under `artifacts/2a/`; CI also uploads its logs.

## Agent coordination and independent review

The owner approved this split: Sol 6.1 medium implemented the model/API/Postgres tests; Sol 6.1 low implemented the narrow client schema/shared fixtures; Luna medium implemented the repeatable acceptance script/evidence draft. The coordinating agent wrote the server validator, integrated authentication/settings/routes/CI/Docker, inspected agent changes and reran the combined checks.

A fresh Sol 6.1 medium reviewer inspected the combined diff independently; see the
[review record](review.md). Two material P2 findings were fixed: Python's oversized-number JSON decoding error now returns a JSON validation response rather than 500, and numeric-host URL acceptance now matches the browser/client. The same narrow decoder correction protects the pre-existing account boundary. Regression fixtures reject invalid/ambiguous numeric hosts while preserving canonical IPv4 and valid query/fragment characters.

The reviewer independently reran 35 editor tests and six database-free content tests at `4b466e2`, rechecked the quality-gate refactors, and reported no remaining material findings. Those content checks used available Python 3.14; the coordinating agent's full tests used target Python 3.13 and real Postgres. This is an AI implementation review, not a professional security audit.

## Interfaces and scope

- `GET/POST /api/notes/`; `GET/PATCH /api/notes/{uuid}/`. Create/detail/update return full content and a strong quoted `"<uuid>:<version>"` ETag. PATCH requires the exact current If-Match; missing is 428, stale/malformed is 412. Foreign/missing notes return the same 404 before mutation preconditions or body validation.
- Lists return `{notes: [...]}` with at most 25 summaries, descending updated time then ascending UUID. Full JSON and full plain text are not fetched for summaries; SQL derives the 160-character preview. `q` searches owned titles/body text, `view` selects active/trash. No pagination or folder filtering yet.
- Defaults: “Untitled note” and the shared empty paragraph document. Only title/content/folder(null) are writable. Owner, version, derived text and timestamps are server-controlled. Folders and trash lifecycle routes belong to 3A; no speculative folder FK or delete endpoint is added here.
- Supported editor nodes/marks and attributes are a strict allowlist. Limits: 10,000 text characters, 64 KiB compact UTF-8 JSON, 20 editor-node levels, 2,000 document nodes and 128 KiB total request. Invalid Unicode/NUL and unsupported URLs/structures fail without persistence. Server validation is authoritative; client validation helps preserve round trips. External links render with fixed safe target/rel attributes and no stored arbitrary attributes/styles.
- Every note operation revalidates the session while holding the user row lock. Creation counts all notes including Trash under that lock; updates compare and advance version transactionally. Account deletion/expiry cleanup cascades notes.

## Hosted status

The initial 2A deployment `4b466e2` reached Live on Render Free (deployment `dep-dbtl11ek1f9s73d1fg6g`, 16 November 2026 at 18:51:39 UTC). HTTPS health, SPA, assets, API 404 and forwarding checks passed. The notes journey failed because the public proxy weakened the origin's strong ETag; all generated accounts were deleted.

Fix `68253470f1da0464a9b1343f6fcf628458ac52bc` adds notes-only `no-transform` alongside `no-store`, retaining strict strong If-Match comparison. The fresh reviewer found no material issue in that fix; 55 backend tests passed again. Cloudflare documents [origin no-transform as preventing compression changes](https://developers.cloudflare.com/speed/optimization/content/compression/). The fix reached Live in deployment `dep-dbtl6igae00c73e8o69g` at 19:03:12 UTC. The identity-only checker still received weak tags. A one-account diagnostic then measured strong tags with `Content-Encoding: br` for Brotli-capable requests, and weak tags for identity/gzip-only clients after decompression. Its account was deleted. This matches [Cloudflare's documented ETag conversion](https://developers.cloudflare.com/cache/reference/etag-headers/).

The checker now has optional `--brotli` using pinned dev dependency `brotli==1.2.1`, with gzip/Brotli/unsupported-encoding transport tests. It retains exact strong ETag assertions and server If-Match semantics. Identity/gzip-only hosted clients currently cannot save using the returned weak tag; this is a measured transport limitation, not a passed universal strong-tag guarantee. The complete two-account hosted journey with Brotli **passed on 17 November 2026**, using the rebuilt checks image and the committed checker. All nine stages passed: two signed-in accounts; formatted creation/retrieval with strong ETags; summaries/body search; cross-account isolation; invalid content rejected without persistence; missing precondition rejected; concurrent saves yielded exactly one save and one conflict with the winner persisted; account cleanup; final completion. Both accounts were deleted through their authenticated account APIs, cascading their notes. No throttle reset or administrative bypass was used.

Source implementation: `68253470f1da0464a9b1343f6fcf628458ac52bc`. [CI passed](https://github.com/ver1812/personal-notes-demo/actions/runs/43934597505), including all backend/frontend/secret checks, the account exit check, production TLS preflight and clean-stack notes exit check. SonarCloud quality gate passed.


## Completion checks — 17 November 2026

The handoff commit `2e5f0c7` passed all repository CI jobs, but its separate SonarQubeCloud app check failed. Authenticated inspection confirmed four medium security findings on implicit dependency synchronization in CI (`uv run`, lines 45 and 48). CI now installs from the frozen lockfile with source builds disabled and invokes the environment executables directly. Two string API preferences use equivalent code-point APIs. No rules, ratings or access settings were relaxed. The owner identified that the Sonar app may have been granted this repository accidentally; its account-wide scope was left unchanged.

Ruff lint/format and all three transport tests passed in the target Python 3.13 checks image. A frozen, no-build dependency dry run passed. All 35 editor tests, TypeScript checks, production build and dependency audit passed on Node 24.22.3 (zero vulnerabilities). A separate read-only reviewer inspected only this completion diff and found no material issue; the original independent implementation review remains the review of the 2A product. Render was confirmed Free and Live at source `6825347`, deployment `dep-dbtl6igae00c73e8o69g`. Final commit CI and closure are recorded in root `Status.md`.


PR #10 merged on 17 November 2026 at 16:28:36 UTC as `58087e3674f5dc55dcec066ca71b9d120e681e30`; issue #9 closed automatically. All checks on final feature head `58b108a` passed, including [final PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/44125695391) and SonarCloud. Render's branch was restored to main with automatic deployment Off, then the merged feature branch was deleted locally/remotely. Accepted hosted source remains `6825347`; the later checker/docs/CI and equivalent unmounted editor changes did not require a redeploy. Full restart state is in root `Status.md`.

[Main merge CI](https://github.com/ver1812/personal-notes-demo/actions/runs/44126198642) passed all four repository jobs on `58087e3`. The separate Sonar main check completed neutral; the final PR quality gate passed.
