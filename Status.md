# Project status and restart instructions

Updated: 24 November 2026. Verify live Git/CI state before new work.

## Current milestone

**3C implementation, independent review and local/CI acceptance are complete. Hosted acceptance and PR closure are pending.**

- [Issue #17](https://github.com/ver1812/personal-notes-demo/issues/17) and [PR #18](https://github.com/ver1812/personal-notes-demo/pull/18) track 3C on `codex/17-demo-polish`.
- Reviewed candidate `b6a9040eec92746ed087e033026b442eb3d36021` passed [candidate PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/46179728299) and [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/46179722188). See [3C evidence](docs/verification/3c/README.md).
- The owner was asked to deploy the specific candidate manually on Render Free and try the hosted demo. Run the focused hosted rehearsal, record review observations and close PR #18 before starting 4A.

## Last accepted milestone — 3B

- Repository: private `ver1812/personal-notes-demo`. Read [guidance](guidance.md) and the [implementation plan](plan/plan.md).
- [PR #16](https://github.com/ver1812/personal-notes-demo/pull/16) carries 3B and closes [issue #15](https://github.com/ver1812/personal-notes-demo/issues/15). Verify live merge, issue closure and [main CI](https://github.com/ver1812/personal-notes-demo/actions) before starting 3C.
- Application candidate `47c1d57c955ae42b46dfe1cf03f6c7bcc300b56b` passed [PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/45433959354), [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/45433939054) and SonarCloud. Documentation-only closeout needs no redeploy.
- [3B checks and screenshots](docs/verification/3b/README.md), [3B independent review](docs/verification/3b/review.md), [3A evidence](docs/verification/3a/README.md) and [2B evidence](docs/verification/2b/README.md).

## What 3B adds

- **Try demo** creates a private workspace with three fictional notes in two folders. The guest account and its session expire 24 hours after creation, with no renewal. A retry in the active guest session returns that workspace.
- Guests can write, search, organise and recover notes with the same workspace APIs. The banner shows the expiry. **End demo** confirms permanent deletion of the current guest's data. Closing the tab preserves the workspace until expiry.
- The guest pool is independent of registered slots and defaults to 50 active guests. The creation throttle is best effort and defaults to two attempts per IP per hour. The existing cleanup removes expired guest workspaces in bounded batches.
- All 69 backend tests and nine local and hosted Chromium journeys passed. Review found two cases where a stale End demo prompt could persist across session changes. Both were fixed.

## Hosted state and limitations

- The [live demo](https://personal-notes-demo.onrender.com) runs on the existing Render Free service and Neon Free database. The site served the reviewed 3B assets by 16:14 GMT on 24 November. HTTPS checks and disposable-account cleanup passed.
- Brotli-capable Chromium received strong ETags. Identity/gzip-only clients can still receive proxy-weakened tags and cannot save with those weak tags. Preserve strict If-Match handling.
- Drafts stay in memory. Browser crashes can lose unsaved text. The [2B evidence](docs/verification/2b/README.md) records the earlier development-only picomatch advisory and scoped audit classifier.

## Try it locally

Run `docker compose up --build --wait` and open <http://localhost:8000>. Choose **Try demo**, edit a fictional note and reload. Open a private window and start a second demo to see its separate sample notes. End each demo when finished.

Run `python3 scripts/writing_check.py` for the isolated browser suite. It creates a disposable Compose database and cleans up its test accounts. Pass the HTTPS origin only when verifying a new deployment, since the hosted suite uses two guest starts and one registered signup. API-only regression checks remain available through `python3 scripts/exit_check.py --notes`.

## Resume rules and remaining increments

“Start <ID>” authorizes only that increment and its established issue → branch → implementation → verification → independent review → evidence → merge/issue closure/branch cleanup workflow. Verify the predecessor PR is merged first. Create a new issue and `codex/` branch from updated main, or resume existing work. Keep the repository private and hosting Free. Leave quota, billing and access settings as configured.

| Increment | Deliverable |
| --- | --- |
| 3C | Desktop/mobile polish, keyboard accessibility and browser rehearsals |
| 4A | Final security checks, threat model and independent assessment |
| 4B | Final deployment, reviewer handoff and v0.1.0 release |
