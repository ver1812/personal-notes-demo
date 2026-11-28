# Project status and restart instructions

Updated: 28 November 2026. Verify live Git/CI state before new work.

## Current milestone

**3A is complete. Personal Notes v0.2.0 was released on 28 November 2026.**

- [v0.2.0 plan](plan/Plan_v0.2.0.md) · [Deployment verification and screenshots](docs/deployment/v0.2.0.md) · [GitHub release](https://github.com/ver1812/personal-notes-demo/releases/tag/v0.2.0)
- The live demo runs commit `aad9e548564b62b3ddc95d426b0785b8d3226352`. Favourites and single-note UTF-8 export passed hosted verification. A note created before deployment retained its content after migration.
- [Export PR #28](https://github.com/ver1812/personal-notes-demo/pull/28) · [Favourites PR #29](https://github.com/ver1812/personal-notes-demo/pull/29) · [Deployment preparation PR #30](https://github.com/ver1812/personal-notes-demo/pull/30)

## v0.1.0 handoff

**4B is complete. Personal Notes v0.1.0 was released on 28 November 2026. The repository is private at the owner's direction.**

- Repository: `ver1812/personal-notes-demo`. Read [guidance](guidance.md) and the [implementation plan](plan/plan.md).
- [PR #22](https://github.com/ver1812/personal-notes-demo/pull/22) carries the 4B handoff and closes [issue #21](https://github.com/ver1812/personal-notes-demo/issues/21).
- The [v0.1.0 release](https://github.com/ver1812/personal-notes-demo/releases/tag/v0.1.0) tags deployed commit `181a47764de2d3e343a23f4fd98a5220cc87361d`. See the [4B verification and walkthrough](docs/verification/4b/README.md), [4A assessment](docs/verification/4a/README.md), [threat model](docs/verification/4a/threat-model.md) and [independent review](docs/verification/4a/review.md).
- [3C checks and screenshots](docs/verification/3c/README.md), [3C independent review](docs/verification/3c/review.md), [3B evidence](docs/verification/3b/README.md) and [3A evidence](docs/verification/3a/README.md).

## What 3C verified

- The demo can be completed by keyboard across desktop and narrow layouts. It has a workspace skip link, focus return after deletion and narrow Back, result announcements, and better contrast and touch targets.
- **Move note** applies the selected folder after confirmation by the user, allowing arrow keys to browse choices. The full title wraps in read-only Trash.
- All ten local Chromium journeys passed. The narrow Firefox 159.0 smoke and the focused hosted Chromium rehearsal passed. The owner confirmed deployment and reported that the demo looked OK.

## Hosted state and limitations

- The [live demo](https://personal-notes-demo.onrender.com) serves v0.2.0 on the existing Render Free service and Neon PostgreSQL 17 database. Hosted HTTPS, note persistence and account cleanup passed.
- Brotli-capable Chromium received strong ETags. Identity/gzip-only clients can receive proxy-weakened tags and cannot save with those weak tags. Preserve strict If-Match handling.
- Drafts stay in memory and can be lost in a browser crash. The [2B evidence](docs/verification/2b/README.md) records the earlier development-only advisory and scoped audit classifier.

## Try it locally

Run `docker compose up --build --wait` and open <http://localhost:8000>. Select **Try demo**, write a sample note, file it with **Move note**, reload, find it by a word in its body, and trash and restore it. End the demo when finished.

Run `python3 scripts/writing_check.py` for the isolated browser suite. Use `--rehearsal-only` to run the keyboard journey with one disposable guest. Passing the HTTPS origin uses normal application admissions and is intended for a new deployment.

## Resume rules

Verify the latest Git and CI state before opening a follow-up issue. Create a new `codex/` branch from updated main. Keep the repository private and hosting Free unless the owner asks to change them. Leave quota, billing and access settings as configured.
