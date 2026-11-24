# 3B — One-click isolated guest demo

[Issue #15](https://github.com/ver1812/personal-notes-demo/issues/15) ·
[PR #16](https://github.com/ver1812/personal-notes-demo/pull/16) ·
[Independent review](review.md)

## Behaviour

- **Try demo** starts a private workspace with three fictional notes in two
  folders. The guest and its session expire 24 hours after creation. Retry in
  the active session resumes the same workspace and keeps the original deadline.
- Guest admission uses its own configured pool and a best-effort two-starts-per-IP
  hourly throttle. The guest, seed data and authenticated database session are
  created in one transaction. The existing bounded cleanup also removes expired
  guest notes and folders.
- Guests use the same notes and folder interfaces and see their expiry in the
  workspace. **End demo** confirms permanent deletion of the current guest
  workspace. Closing the tab preserves the workspace until expiry. Standard
  logout ends the session and leaves its workspace for expiry cleanup.
- Registered account settings and password sign-in are unavailable to guests.
  An active registered session cannot be replaced by starting a demo.

## Verification

The reviewed candidate is `47c1d57c955ae42b46dfe1cf03f6c7bcc300b56b`.

On 24 November 2026, 69 backend regressions passed on Python 3.13 and PostgreSQL
17, with three response-transport tests, Ruff and the migration consistency
check. Tests simulated the expiry deadline and delayed cleanup, verified rollback
after session provisioning fails, and exercised separate pool capacity,
concurrent admission, CSRF and ownership.

The browser suite uses three disposable accounts in all: two guest workspaces
and one registered test account. It verifies protected draft recovery, isolation,
persistence through reload and closing a tab, and the end of both guest
workspaces. Run it with `python3 scripts/writing_check.py`. Passing the HTTPS
origin uses the normal application admissions and cleans up the generated data.

All nine local Chromium journeys passed in 16.5 seconds. The desktop and mobile
captures use the disposable guest data from that run.

[Desktop guest workspace](desktop.png) · [Mobile guest workspace](mobile.png)

[Candidate PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/45433959354)
and [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/45433939054)
passed all five jobs. SonarCloud passed.

## Hosted acceptance — 24 November 2026

The existing Render Free origin was serving the reviewed candidate's compiled
assets by 16:14 GMT. The live responses matched `index-CdJhPk3_.js` and
`index-6pdDiRX-.css` from the local candidate build.

- `python3 scripts/hosted_check.py https://personal-notes-demo.onrender.com`
  passed HTTPS health, SPA, assets, missing routes, redirects and security headers.
- `python3 scripts/writing_check.py https://personal-notes-demo.onrender.com`
  passed all nine real-origin Chromium journeys in about 1.3 minutes. The guest
  journey took 18.7 seconds. The suite verified that ending one guest left the
  other intact and verified session closure for both. It also verified cleanup
  of its disposable registered account.
- Hosted acceptance used the normal two guest creation attempts and one
  registered signup. No hosting, billing or quota settings were changed as part
  of these checks.
