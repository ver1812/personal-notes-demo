# Project status and restart instructions

Updated: 17 November 2026. Completion is in progress; verify live Git/CI state before resuming.

## Current completion update

- Hosted Brotli acceptance passed in full on 17 November, including exact 200/412 race behavior, persisted winner, owner isolation and deletion of both generated accounts.
- Handoff commit `2e5f0c7` passed repository CI, but SonarQubeCloud failed on four CI dependency-installation findings. Authenticated inspection identified them; a narrow CI hardening fix is being validated. No check was suppressed or access setting changed.
- Existing issue #9 and draft PR #10 remain in use. Merge, Render main-branch restoration and feature-branch cleanup remain pending final CI.
- The older handoff below is historical where superseded by this update. Do not rerun hosted signup acceptance unnecessarily; the normal quota remains enforced.

## Where we are

- Repository: private `ver1812/personal-notes-demo`.
- Source of truth: [guidance.md](guidance.md), then [plan/plan.md](plan/plan.md).
- **1A, 1B and 1C are merged.** Main includes the reviewed authentication increment; the 1C merge was `a24998d55c4697d15863ed1224b8ea1d903af803`.
- **2A is implemented and locally verified, but its hosted acceptance and merge are unfinished.** Do not begin 2B yet.
- Existing issue: [#9](https://github.com/ver1812/personal-notes-demo/issues/9). Existing draft PR: [#10](https://github.com/ver1812/personal-notes-demo/pull/10).
- Branch: `codex/9-private-notes`. Resume this branch/issue/PR; do not create duplicates or overwrite it from main.
- The browser UI still shows workspace placeholders. The editor and autosave are **2B**. 2A supplies the private notes API and shared editor schema, not a usable writing screen.

## 2A implementation and evidence

Implemented: owned create/list/detail/PATCH, strict bounded editor JSON validation, server-derived search/preview text, owner-scoped search, quota admission locks, session revalidation, and exact strong ETag conditional saves. Folder relationships and trash lifecycle are deferred to 3A.

Verified:

- **55 backend tests**, target Python 3.13 / Postgres 17.
- **35 editor tests**, Node 24; TypeScript/build/npm audit passed.
- Clean Compose `python3 scripts/exit_check.py --notes` passed again after the proxy-header change: formatted persistence, account separation/search, invalid writes rejected without mutation, missing If-Match 428, simultaneous saves exactly 200/412, cleanup and persistence after service replacement.
- Production runtime/TLS check and HTTPS route/security-header checks passed.
- Independent Sol 6.1 medium review found oversized-number JSON decoding and URL host parsing defects; both were fixed with regressions. No remaining material findings in the implementation, header fix or final transport diff.
- Last verified application-source CI: [6825347 run](https://github.com/ver1812/personal-notes-demo/actions/runs/43934597505), all checks including SonarCloud passed. Documentation commit `cf5488b` also passed CI. The final handoff/transport commit needs its own CI result checked after push.
- Final checker adds **3 passing transport tests**, including real Brotli round trip. These test harness transport, not new product behavior.

See [2A evidence](docs/verification/2a/README.md) and [independent review](docs/verification/2a/review.md). Raw logs are ignored under `artifacts/2a/`; CI retains downloadable artifacts.

## Exact hosted state and outstanding problem

- Public origin: <https://personal-notes-demo.onrender.com>.
- Render service: `srv-dbt2jegae00c739fu7u0`, Free plan. Neon remains Free. Do not add a payment method or upgrade resources.
- Current observed live source: **`68253470f1da0464a9b1343f6fcf628458ac52bc`**.
- Render deployment: `dep-dbtl6igae00c73e8o69g`, observed Live at **19:03:12 UTC, 16 November 2026**.
- Service Git branch was set to `codex/9-private-notes`; restore/verify `main` when merging and deleting the branch. Keep manual deployment settings unless explicitly instructed otherwise.
- Render plugin is installed but its calls return an unknown-tool error. The successful fallback was the owner's signed-in normal Chrome Render dashboard. Browser controls were intermittent; the owner manually deployed the final source. Do not ask the owner to sign in inside ChatGPT again by default.

The original Python checker did not negotiate Brotli. Render compresses responses with Brotli; Cloudflare decompression for identity/gzip-only clients weakens ETags. `no-store, no-transform` alone did not eliminate this. A same-note diagnostic observed **strong ETags for `br` / `gzip, br` requests**, and **weak ETags for identity/gzip-only requests**. The server correctly rejects weak If-Match tokens. Do not strip `W/`, relax preconditions or claim this limitation is resolved universally.

The checker now has `--brotli`, using **dev-only pinned `brotli==1.2.1`**, decoding Brotli/gzip before JSON. It retains strong-tag assertions. The full two-account hosted acceptance with that transport has **not run**.

All generated accounts were deleted through their authenticated account APIs. The normal IP signup quota (3/hour) was used by acceptance/diagnostic runs. The next fixed window starts **20:00 UTC on 16 November 2026**; if resuming later this date restriction is already past. Never reset production throttles or create admin fixtures to bypass it.

## Remaining 2A steps, in order

1. Read current Git status, PR #10, issue #9 and CI for the latest handoff commit. Preserve any owner edits. Reuse existing independent-review evidence; do not restart the implementation or full agent team.
2. Run the Brotli-capable hosted checker after the signup allowance is available. With uv installed:

   ```sh
   uv run --frozen python scripts/notes_check.py https://personal-notes-demo.onrender.com --brotli
   ```

   Or use Docker (already used successfully in this project):

   ```sh
   docker build --target checks -t notes-checks .
   docker run --rm -v "$PWD/scripts:/app/scripts:ro" notes-checks .venv/bin/python scripts/notes_check.py https://personal-notes-demo.onrender.com --brotli
   ```

3. Require all hosted stages to pass, including exactly one successful concurrent save, persisted winner, owner isolation and account cleanup. If another failure occurs, preserve the result, fix its cause and rerun affected checks; do not label the hosted exit check passed.
4. Update evidence, this status file and PR body with actual final results/source/deployment. Explicitly retain the identity/gzip-only transport limitation unless a verified fix removes it. Checker/docs-only commits do not require redeploying unchanged app code.
5. When review, hosted acceptance and final CI are green, finish the established workflow: mark PR ready, merge, verify issue #9 closed, delete the feature branch locally/remotely, synchronize main, verify clean Git state and main CI. Verify Render follows `main`, changing its branch setting if needed; do not leave it pointing at a deleted feature branch.
6. Report evidence and local instructions. Stop before 2B.

## How to try the current work locally

```sh
docker compose up --build --wait
python3 scripts/notes_check.py http://localhost:8000
```

The browser at <http://localhost:8000/workspace/notes> offers accounts/settings and placeholders. The script demonstrates the notes API using two generated accounts and deletes them afterward. For an isolated fresh-stack exit check, use `python3 scripts/exit_check.py --notes`; it leaves the ordinary Compose database untouched.

## What “Start 2A”, “Start 2B”, etc. means

Treat **“Start <ID>”** as permission to implement **only that named increment** from the plan, following the established issue → branch → implementation → tests/exit check → independent review → evidence → verified merge/issue closure/branch cleanup workflow. Stop before the next increment. Keep the repository private and hosting Free; do not change billing, reset quotas or grant additional access. Ask only for an unavoidable account/access action or a consequential change outside the approved scope.

Always read this file, guidance and plan first. Verify the predecessor is complete and merged. For a new increment create its issue first, then a `codex/` branch from updated `main`. If the named increment already has an open issue/branch/PR, **resume it**. If its predecessor is unfinished, finish/identify that prerequisite before starting new feature work. “Start 2A” currently means completing the remaining steps above, not rebuilding 2A.

Use subagents for independent bounded tasks when the owner asks for them. The agreed mix was Sol 6.1 medium (implementation/review), Sol 6.1 low (small specified work), and Luna medium (bounded scripts/docs), with the primary agent integrating and checking the final result. Conserve quota: do not repeat completed reviews or spin up a full team just to finish this handoff.

Suggested next-chat prompt:

> Read Status.md, guidance.md and plan/plan.md. Resume 2A only from the existing issue #9, PR #10 and codex/9-private-notes branch. Finish the remaining verification and closure steps in Status.md. Do not repeat completed implementation or start 2B. Report evidence and how I can try it locally.

## What remains after 2A

| Increment | Deliverable |
| --- | --- |
| 2B | Actual editor UI, autosave, save failures and two-tab conflict recovery |
| 3A | Folders, move/unfile, Trash, restore and permanent deletion |
| 3B | Isolated one-click guest demo and expiry/cleanup journeys |
| 3C | Desktop/mobile polish, keyboard accessibility and full browser rehearsals |
| 4A | Final security checks, threat model and independent assessment |
| 4B | Final deployment, reproducible reviewer handoff and v0.1.0 release |

2A has a small verification/closure remainder. The complete application still has six planned increments; do not try to fit all of them into the remaining 15% of this usage window.
