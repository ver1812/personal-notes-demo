# 3A — Organise and recover notes

[Issue #13](https://github.com/ver1812/personal-notes-demo/issues/13) ·
[PR #14](https://github.com/ver1812/personal-notes-demo/pull/14) ·
[Independent review](review.md)

## Behaviour

- The workspace supports up to ten folders per account. Folder names are trimmed
  and unique per owner ignoring case. Owners can create, rename and delete folders
  and move their notes between folders and **No folder**.
- Deleting a folder unfiles its active and trashed notes and advances each
  affected revision in the same transaction. Trashed notes are read-only and
  excluded from active search. Restore preserves the content and any surviving
  folder. Only confirmed permanent deletion of a trashed note frees a note slot.
- The editor flushes pending saves before moves and trashing. These actions,
  restores and permanent deletions use the exact current strong ETag. Failed saves
  and stale revisions retain the open draft and its existing recovery controls.

## Local verification

On 24 November 2026, for reviewed application candidate
`3ed5abe7f842fff40fb84ff22ee6448333a3cb0d`:

- 60 backend tests passed on Python 3.13 and PostgreSQL 17, including folder
  isolation, name and quota limits, the concurrent creation check, stale
  lifecycle revisions and the folder-deletion-to-restore journey. Ruff, three
  transport tests, migration consistency and migration of an empty database also
  passed.
- Node 24 passed TypeScript, the production build, 35 editor tests and 21
  Vitest tests. The dependency audit returned zero production or development
  advisories during verification.
- All eight local Chromium journeys passed in 14.2 seconds. The suite covered
  the existing writing and recovery flows plus folder creation/rename, pending
  saves before a move, failed-save recovery before
  trashing, two-tab reopening, read-only Trash, delayed reads during restore,
  body search after reload, quota navigation and confirmed permanent deletion.
  Runs use fictional data and verify disposable-account cleanup.

Repeat the local browser acceptance with `python3 scripts/writing_check.py`. It
builds an isolated Compose stack and removes its disposable volume. To run the
same journey on an accepted deployment, pass its HTTPS origin as the only
argument. The hosted journey uses one normal signup and deletes its generated
account and data.

CI explicitly runs Bash so pipeline failures propagate through `tee`.

[Desktop Trash](desktop.png) · [Mobile Trash](mobile.png)

## Candidate CI and hosted status

Both [PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/45427472470)
and [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/45427455600)
passed all five jobs on the reviewed application candidate. SonarCloud passed.

## Hosted acceptance — 24 November 2026

The owner manually deployed the reviewed application candidate to the existing
Render Free service. [Deployment dep-dc2r33etlv9c738u6a90](https://dashboard.render.com/web/srv-dbt2jegae00c739fu7u0/deploys/dep-dc2r33etlv9c738u6a90)
shows the exact source SHA, successful startup migrations and the service live
at 15:48:16 GMT.

- `python3 scripts/hosted_check.py https://personal-notes-demo.onrender.com`
  passed real-origin health, SPA reload, assets, redirect, missing-route and
  security-header checks with certificate validation enabled. The served assets
  were `index-CAjg2TmX.js` and `index-Tg6giUZr.css`.
- `python3 scripts/writing_check.py https://personal-notes-demo.onrender.com`
  passed all eight Chromium journeys in 50.4 seconds, including the restoration
  and quota exit checks. The suite verified authenticated deletion of the one
  disposable account used for the run. It used ordinary application routes.
- The existing proxy limitation still applies to clients that receive weak
  ETags. Hosted acceptance exercised strong ETags in Chromium.
