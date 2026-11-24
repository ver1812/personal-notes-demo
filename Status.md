# Project status and restart instructions

Updated: 24 November 2026. Verify live Git/CI state before new work.

## Current milestone

**3A implementation, independent review and local/CI/hosted acceptance are complete. Do not start 3B without the owner's instruction.**

- Repository: private `ver1812/personal-notes-demo`. Read [guidance](guidance.md) and the [implementation plan](plan/plan.md).
- [PR #14](https://github.com/ver1812/personal-notes-demo/pull/14) carries 3A and closes [issue #13](https://github.com/ver1812/personal-notes-demo/issues/13). Verify live merge, issue closure and [main CI](https://github.com/ver1812/personal-notes-demo/actions) before starting 3B.
- Application candidate `3ed5abe7f842fff40fb84ff22ee6448333a3cb0d` passed [PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/45427472470), [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/45427455600) and SonarCloud. Documentation-only closeout needs no redeploy.
- [3A checks and screenshots](docs/verification/3a/README.md), [3A independent review](docs/verification/3a/review.md), [2B evidence](docs/verification/2b/README.md), [2A evidence](docs/verification/2a/README.md).

## What 3A adds

- Account owners can create, rename and delete folders, then move notes between folders and **No folder**. Deleting a folder unfiles its active and trashed notes and advances each affected revision.
- Trash is read-only. Restore preserves the content and surviving folder. Permanent deletion requires confirmation and frees a note slot. The 25-note limit includes Trash and the 10-folder limit is per account.
- Move and trash flush pending saves and use the acknowledged strong ETag. Failures keep the draft and its recovery controls. Drafts stay in memory and a browser crash can still lose unsaved typing.
- 60 backend tests, 35 editor tests and 21 Vitest tests passed. All eight Chromium journeys passed locally and on hosted HTTPS. The separate read-only review found two stale-detail cases, both corrected and covered by browser regressions.

## Hosted state and limitations

- [Demo](https://personal-notes-demo.onrender.com) runs on the existing Render Free service and Neon Free database. The owner manually deployed `3ed5abe`. The [deployment](https://dashboard.render.com/web/srv-dbt2jegae00c739fu7u0/deploys/dep-dc2r33etlv9c738u6a90) was live by 15:48 GMT on 24 November. HTTPS checks and disposable-account cleanup passed.
- Brotli-capable Chromium received strong ETags. Identity/gzip-only clients can still receive proxy-weakened tags and cannot save with those weak tags. Preserve strict If-Match handling.
- The 3A audit reported zero advisories on the locked dependencies at the time of verification. The existing scoped classifier and the [2B advisory history](docs/verification/2b/README.md) record the earlier development-only picomatch finding.

## Try it locally

Run `docker compose up --build --wait` and open <http://localhost:8000>. Create a folder, move a fictional note into it, trash the note, delete its folder, then restore it and find it in **No folder**.

Run `python3 scripts/writing_check.py` for the isolated browser suite. It uses a disposable Compose database and deletes its test account. Pass the HTTPS origin only when verifying a new deployment, since the hosted suite uses a normal signup slot. API-only regression checks remain available through `python3 scripts/exit_check.py --notes`.

## Resume rules and remaining increments

“Start <ID>” authorizes only that increment and its established issue → branch → implementation → verification → independent review → evidence → merge/issue closure/branch cleanup workflow. Verify the predecessor PR is merged first. Create a new issue and `codex/` branch from updated main, or resume existing work. Keep the repository private and hosting Free. Leave quota, billing and access settings as configured.

| Increment | Deliverable |
| --- | --- |
| 3B | Isolated one-click guest demo and expiry/cleanup journeys |
| 3C | Desktop/mobile polish, keyboard accessibility and browser rehearsals |
| 4A | Final security checks, threat model and independent assessment |
| 4B | Final deployment, reviewer handoff and v0.1.0 release |
