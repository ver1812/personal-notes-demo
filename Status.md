# Project status and restart instructions

Updated: 28 November 2026. Verify live Git/CI state before new work.

## Current milestone

**4A security assessment and independent review are complete. 4B is the next increment and owns the release deployment and tag.**

- Repository: private `ver1812/personal-notes-demo`. Read [guidance](guidance.md) and the [implementation plan](plan/plan.md).
- [PR #20](https://github.com/ver1812/personal-notes-demo/pull/20) carries 4A and closes [issue #19](https://github.com/ver1812/personal-notes-demo/issues/19). Verify the merge, issue closure and [main CI](https://github.com/ver1812/personal-notes-demo/actions) before starting 4B.
- Reviewed application candidate `9c33b20940446bb3cddacf55143bb230a066a7a4` passed [PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/46183303458) and [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/46183208923). Record the exact release SHA and verify the deployed build in 4B.
- [4A assessment](docs/verification/4a/README.md), [threat model](docs/verification/4a/threat-model.md) and [independent review](docs/verification/4a/review.md).
- [3C checks and screenshots](docs/verification/3c/README.md), [3C independent review](docs/verification/3c/review.md), [3B evidence](docs/verification/3b/README.md) and [3A evidence](docs/verification/3a/README.md).

## What 3C verified

- The demo can be completed by keyboard across desktop and narrow layouts. It has a workspace skip link, focus return after deletion and narrow Back, result announcements, and better contrast and touch targets.
- **Move note** applies the selected folder after confirmation by the user, allowing arrow keys to browse choices. The full title wraps in read-only Trash.
- All ten local Chromium journeys passed. The narrow Firefox 159.0 smoke and the focused hosted Chromium rehearsal passed. The owner confirmed deployment and reported that the demo looked OK.

## Hosted state and limitations

- The [live demo](https://personal-notes-demo.onrender.com) serves the reviewed 3C assets from `b6a9040eec92746ed087e033026b442eb3d36021` on the established Render Free service and Neon PostgreSQL 17 database. HTTPS checks, disposable guest cleanup and the 4A hosted cookie check passed.
- Brotli-capable Chromium received strong ETags. Identity/gzip-only clients can receive proxy-weakened tags and cannot save with those weak tags. Preserve strict If-Match handling.
- Drafts stay in memory and can be lost in a browser crash. The [2B evidence](docs/verification/2b/README.md) records the earlier development-only advisory and scoped audit classifier.

## Try it locally

Run `docker compose up --build --wait` and open <http://localhost:8000>. Select **Try demo**, write a sample note, file it with **Move note**, reload, find it by a word in its body, and trash and restore it. End the demo when finished.

Run `python3 scripts/writing_check.py` for the isolated browser suite. Use `--rehearsal-only` to run the keyboard journey with one disposable guest. Passing the HTTPS origin uses normal application admissions and is intended for a new deployment.

## Resume rules and remaining increments

“Start <ID>” authorizes only that increment and its established issue → branch → implementation → verification → independent review → evidence → merge/issue closure/branch cleanup workflow. Verify the predecessor PR is merged first. Create a new issue and `codex/` branch from updated main, or resume existing work. Keep the repository private and hosting Free. Leave quota, billing and access settings as configured.

| Increment | Deliverable |
| --- | --- |
| 4B | Final deployment, reviewer handoff and v0.1.0 release |
