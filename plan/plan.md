# Personal Notes — implementation plan for v0.1.0

**Status:** Revised after the ChatGPT and Claude reviews of commit `9184e4f`. This is a specification, not a claim that the app or checks exist. [Planning issue #1](https://github.com/ver1812/personal-notes-demo/issues/1) and [workflow guidance](../guidance.md) cover the planning branch and development process.

**Release demonstration:** A visitor clicks **Try demo**, writes and formats a note, moves it into a folder, reloads, finds it by a word in its body, trashes it and restores it. A second visitor sees a separate workspace. The repository shows the test that proves this separation. Someone who wants a return visit can sign up and sign in instead.

**Why this project:** Rebuild an earlier hobby project as a usable security-focused Python/full-stack portfolio demo. Describe this implementation using its actual release date and verified features. Operators can read the database. Private notes here means the server controls which user can access them. Do not describe this release as a password manager or claim end-to-end encryption or two-factor authentication.

## How to use this plan

Read the product and API contracts once. Then pick **one numbered increment** below; each can be handed to a fresh implementer. Start from the previous increment's merged work and read its PR, not just its checked boxes. Use a GitHub issue, a short-lived `codex/…` branch, focused commits and a reviewed PR. Group adjacent increments in one PR only if the changes remain easy to review. Model choice and independent-review workflow belong in guidance.md.

| Milestone | Ordered increments | Demonstrable result |
| --- | --- | --- |
| M1. Foundation and accounts | 1A → 1B → 1C | A free hosted app with working sessions and private account settings |
| M2. Private writing | 2A → 2B | A user creates a formatted note, reloads it, and cannot overwrite a newer edit silently |
| M3. Usable demo | 3A → 3B → 3C | The two-minute release demonstration works on desktop and mobile |
| M4. Evidence and release | 4A → 4B | Reviewed commit, working demo, reproducible setup and tagged release |

**Start here:** finish the documentation PR for #1, then take **1A only**. Product implementation belongs on a new branch from updated main. Do not recreate the repository, close #1 prematurely or run the whole plan on a single instruction to implement an increment.

**Release boundary:** Accounts (including password change/deletion), scoped notes, simple formatting, basic conflict protection, search, one level of folders, Trash/restore, a private guest demo, accessible responsive UI, testing and free deployment are required. Defer favourites, pagination, tablet-specific navigation, custom keyboard shortcuts, extra browser CI, offline drafts, password recovery/email, attachments, tags, sharing and collaboration. Credential storage, MFA and end-to-end encryption require a later design; do not build scaffolding now.

## Product and technical contracts

**Architecture.** One repository, one deployable application, one Postgres database. Django 5.2 LTS + DRF on Python 3.13; React 19 + TypeScript, Vite, React Router, TanStack Query, Tailwind, selected shadcn/ui components and open-source Tiptap 3. Use Node 24, npm and uv with committed lockfiles. Start with PostgreSQL 17 in Compose and CI; match the hosted major. At setup select supported compatible security patches and pin them. Use Gunicorn + WhiteNoise to serve the compiled SPA and API from one origin; use Vite's API proxy in development. No Redis, separate frontend host, email service or background worker.

**Identity and deadlines.** Database-backed Django sessions. Registered usernames: 3–30 ASCII letters, digits or underscores, lowercased and unique; reserve the prefix `demo_`. Passwords: 15–128 characters, spaces/Unicode allowed, common-password and similarity checks, Django Argon2 hasher. Sign-up signs the user in. Password change and account deletion require the current password; change invalidates existing sessions including the current one. Login errors are generic. No forgotten-password recovery. Registered session: fixed 12-hour maximum; registered account: expires 30 days from registration or last successful sign-in. Guest: fresh account with an unusable password, expires 24 hours after creation. Enforce these limits before granting access or extending expiry. Display retention and sample-data guidance before entry. Ending a demo deletes it; closing a tab does not. No guest conversion or shared demo password.

**Data and limits.** Define the custom user before the first migration. User: normalised username, guest flag and expiry. Folder: UUID, owner, trimmed name (1–60, unique per owner ignoring case). Note: UUID, owner, optional folder, title (up to 200 characters), validated editor JSON, derived plain text, timestamps, nullable trash timestamp and integer version. Server assigns ownership and versions. Only an owner's folder can be assigned to their note. Deleting an account removes its data. Deleting a folder preserves all its notes, including trashed ones, in No folder.

- Demo defaults: at most **25 notes including Trash** and **10 folders** per account. A full note quota offers a link to Trash to permanently delete a note; moving it to Trash does not free a slot. Limit note bodies to 10,000 text characters and 64 KiB encoded JSON; reject excessive nesting (>20 levels), node count (>2,000) or total request size (>128 KiB). Limit search to 200 characters.
- Reserve **50 active registered and 50 active guest accounts** as independently configurable starting limits, not a traffic forecast. Expired accounts occupy neither pool. Serialize admission per pool with a Postgres row lock before counting active accounts and inserting, in one transaction. For note/folder creation lock the owning user row before checking its quota. A simple count followed by an unlocked insert is insufficient.
- Check expiry on every private request. Use one idempotent cleanup routine, callable as a management command, after migrations at startup and before account admission. Delete expired workspace data in bounded batches and prune expired session/throttle records. Recheck expiry when deleting so a successful renewal cannot be removed by stale cleanup. Access denial is immediate; physical deletion can wait until cleanup. No daily CI job or production database credentials in GitHub Actions.
- Login: database-backed django-axes for five failed attempts per username/IP pair with 15-minute cooldown. For sign-up and guest creation use a coarse per-IP throttle (starting at three and two creations/hour respectively); bound repeated current-password checks too. Use Django's database cache for coarse throttles, provision its table, and document that throttling is best effort. Trust only the verified provider proxy when determining address/scheme. Do not claim protection from distributed denial of service.

**API.** All endpoints below are under `/api/`; requests and errors are JSON. Use Django's session/CSRF facilities, including explicit CSRF protection on anonymous mutations. Client bootstraps a CSRF token and refreshes it after login. Production session cookies are Secure, HttpOnly and SameSite=Lax; use HTTPS, explicit allowed hosts/origins and no-store on private/session responses. No session tokens or note drafts in persistent browser storage. Strip query strings and credentials from logs under application control; check provider logging separately.

| Resource | Operations and observable behaviour |
| --- | --- |
| Health/session | GET health/, auth/csrf/, auth/session/. Health reveals no secrets; session reports signed-in state, account type and expiry. |
| Accounts | POST auth/signup/, auth/login/, auth/logout/, auth/change-password/; DELETE auth/account/. Deletion requires confirmation in UI and password verification by server. |
| Demo | POST auth/demo/ creates and seeds a guest in a transaction. An active guest retry resumes that workspace. A signed-in registered user cannot be replaced by demo creation. POST auth/demo/end/ only deletes the current guest. Standard logout ends access; abandoned guest data expires. |
| Notes | GET/POST notes/, GET/PATCH notes/{id}/; POST notes/{id}/trash/ or restore/; DELETE notes/{id}/ permanently deletes only a trashed note. Trashed notes are read-only except restore/permanent deletion. |
| Lists | Return at most 25 summaries, newest updated first with UUID tie-break; fetch body only for the opened note. Filter by active/Trash view and optional owned folder. Case-insensitive server-side search matches title **or** derived body text within that view. No page parameter or search service. |
| Folders | GET/POST folders/, PATCH/DELETE folders/{id}/. Use an explicit null folder for No folder. Restoring a note whose folder disappeared leaves it unfiled. |

Resolve ownership before all object reads, mutation preconditions and relationship checks. Foreign and missing object IDs produce the same 404; lists never return foreign records. Reject attempts to write server-managed fields. Return readable field errors, distinct quota/capacity error codes and 429 with retry information for rate limits. The release documents and checks the native Django routes in the [JSON API reference](../docs/api.md). A generated OpenAPI schema remains in the backlog.

**Autosave contract.** Return a strong quoted ETag on note creation/detail and after successful changes that retain the note. Every mutation of an existing note requires its last ETag in If-Match; creation is exempt. Compare the expected version and write/increment atomically under the same transaction. Return 428 for a missing precondition and 412 for a stale one; neither changes data. Folder deletion that changes notes' folder assignment must also advance affected versions. Deletion returns no replacement tag. A GET body and its version must represent the same snapshot.

The editor owns its in-memory draft. Debounce saves about 800 ms; allow one request in flight and coalesce any subsequent edits. An acknowledgement advances the known version, never replaces current text. Refetches and old responses cannot reset a dirty draft or a different open note. On internal navigation flush pending edits; if unsuccessful, remain in the editor with Retry or explicit discard. On conflict stop automatic retries, retain the draft and offer **Copy my text** or **Reload saved version** with confirmation before discard. On expiry allow copying before sign-in; never replay the draft into a different account. Warn on closing a dirty tab when supported. Browser crashes can lose unsaved changes.

**Visual brief.** Personal Notes uses white and cool-grey surfaces, dark slate text, blue accents and system fonts. Design the writing and finding flows together. Full width: navigation (All notes, Folders, Trash, Settings) | note list (search, new note, title/preview/date) | editor (title, folder, compact toolbar, body, save status). Narrow width, including tablets without room for three panes: a list with a labelled view/folder selector → editor with Back and save status. No third layout. Preserve readable line length, visible focus, named buttons, clear error recovery and a usable keyboard path. Light theme only.

## Increment checklists

Complete steps top to bottom. The **exit check** is the evidence to attach to the PR; a screenshot or a model's assertion cannot substitute for a permission or persistence test.

### 1A — Local skeleton, database and CI

**Input:** merged planning baseline. **Output:** a fresh clone runs the same basic stack used by CI.

- [x] Scaffold backend and frontend, add lockfiles, a safe environment example and ignore rules. Put the custom user model and auth setting in place **before** creating or running initial migrations.
- [x] Add Compose app/database services with a named database volume. Build React assets in a multi-stage Docker image. Route recognised SPA paths to the entry document; unknown API routes return JSON 404 and missing static assets return 404.
- [x] Expose a minimal health endpoint. Render the workspace shell in desktop and narrow layouts; include labelled placeholders, not pretend working features. Record both views for owner feedback.
- [x] Document and run one clean-start command and the migration/test commands. Configure Linux CI for backend tests against Postgres, Python lint, TS checks, frontend build and secret scanning. Give PR jobs read-only permissions and disposable credentials.
- [x] **Exit check:** clean build → migrate empty DB → healthy API and rendered shell. Restart Compose without losing a test record. Open a deep SPA link, a missing API route and a missing asset. Attach command results and desktop/mobile shell images.

Evidence for 1A: [commands, results and desktop/mobile captures](../docs/verification/1a/README.md). Independent PR review remains required before merge.

### 1B — Prove the free deployment path early

**Input:** 1A image. **Output:** a working test URL serving only the skeleton.

**Verified:** the skeleton is hosted on Render Free with Neon Free PostgreSQL 17.
The actual HTTPS, redeploy-persistence and idle/cold-start checks passed on
15 November 2026. [1B evidence](../docs/verification/1b/README.md) records the deployed
commit and measurements. [PR #6](https://github.com/ver1812/personal-notes-demo/pull/6)
was merged as `084216a`; authentication is implemented in 1C.

- [x] Verify [Render Free](https://render.com/docs/free) and [Neon Free](https://neon.com/pricing) terms and zero-spend settings at provisioning time. Use free tiers only; use no payment method where an overage cannot otherwise be prevented. If unavailable, keep Compose runnable, report the hosted check as blocked and revisit free hosting. Never substitute a paid tier.
- [x] Configure the runtime secret and TLS database connection in the hosting provider, not the image or PR CI. Fail startup on missing production settings or failed migrations. Keep persistent data out of the web service filesystem. Use one Gunicorn worker/two threads as an initial measurement point.
- [x] Enable HTTPS, correct host/proxy settings, debug off, a restrictive CSP compatible with the editor, secure response headers, and no exposed admin or browsable API. Document how to deploy a reviewed commit and locate sanitised startup errors.
- [x] **Exit check:** verify the actual HTTPS health URL, direct SPA reload and API 404, database persistence across redeploy and a cold start. Record only non-sensitive configuration and observations. Do not advertise an unfinished demo or enable unrestricted sign-up before 1C passes.


### 1C — Registered accounts and real sessions

Evidence: [1C implementation and hosted checks](../docs/verification/1c/README.md).
The [independent authentication review](../docs/verification/1c/review.md), its two fixes,
36 backend tests and actual HTTPS verification are complete in [PR #8](https://github.com/ver1812/personal-notes-demo/pull/8).

**Input:** 1A locally; 1B for hosted verification. **Output:** a visitor can create an account, sign out and return to their own empty workspace.

- [x] Build CSRF/session bootstrap, sign-up/login/logout, expiry enforcement and the registered admission pool. Implement cleanup and expiry now, before enabling public account creation. Add tests with a controlled clock.
- [x] Use Django auth/Argon2 and configured password validators. Add Axes, creation/current-password throttles and the database cache. Include password change and confirmed deletion. Do not expose privilege or guest fields in registration.
- [x] Wire entry, authentication and settings forms. Disclose sample-data use, the 30-day rule and lack of forgotten-password recovery. Clear queries, editor memory and navigation state on sign-out or account switch.
- [x] Test valid and invalid input, normalisation, missing/invalid CSRF on anonymous and authenticated writes, session rotation, password-change invalidation across two sessions, expiry before cleanup, and confirmed deletion.
- [x] **Exit check:** repeat sign-up → sign-out → sign-in on the real HTTPS origin using disposable accounts. Verify cookie flags and CSRF failures; check two concurrent legitimate sign-ins against the free instance's memory and latency. Adjust worker concurrency before reducing password-hashing cost. Record measured results and have the auth diff reviewed.

### 2A — Store, validate and retrieve private notes

Evidence: [2A local verification, interfaces and independent review](../docs/verification/2a/README.md).
The writing interface/autosave remains in 2B; folder relationships/lifecycle remain in 3A.

**Input:** 1C sessions and empty workspace. **Output:** a signed-in user can create and retrieve their own validated note.

- [x] Migrate the Note model with version, owner, content and derived preview/search text. Default new documents to an empty paragraph with display title “Untitled note”. Use the same default document shape on client and server.
- [x] Configure only document, paragraph, text, hard break, h2/h3, ordered/bullet lists and list items, bold, italic and HTTP(S) links. Implement one bounded server-side schema validator that also derives plain text; use shared fixtures for editor round trips. Disallow raw HTML, arbitrary attributes/styles and embeds; strip unsupported formatting on paste. Validate absolute link URLs and render external links safely.
- [x] Add owner-scoped create, list, detail and conditional edit endpoints, enforcing request/content/quota limits. Cover note creation under concurrent requests and versioned updates against Postgres. Add server-side title/body search; keep list results small.
- [x] **Exit check:** account A saves formatted content; B cannot discover, read or change it, including through search. Invalid editor structures and unsupported links are rejected without persistence. In a simultaneous save with the same ETag, exactly one update succeeds.

### 2B — Write, autosave and recover

Evidence: [2B implementation, local/CI/hosted acceptance and independent review](../docs/verification/2b/README.md).

**Input:** 2A API and fixtures. **Output:** the first complete writing journey.

- [x] Build list → create/open → edit flows with the narrow Tiptap toolbar. Distinguish loading, empty workspace and no search results. Search within the current view and discard stale search responses.
- [x] Implement the autosave contract above. Show Unsaved, Saving, Saved and Couldn't save with Retry. Folder movement and lifecycle actions in 3A must share the same version handling. On session loss protect the in-memory draft until the person copies or discards it.
- [x] Use Vitest for delayed replies, rapid edits, failed saves, background refetch and navigation; use a browser journey for signup → edit → reload → original formatting/content. Test the conflict recovery path when the account already holds 25 notes.
- [x] **Exit check:** in two tabs edit the same note. The first accepted edit survives; the second tab explains the conflict and allows copying. Simulate a failed save and recover without retyping. Have a fresh reviewer inspect the ownership and autosave diffs before building on them.

### 3A — Organise and recover notes

Evidence: [3A local, CI and hosted acceptance](../docs/verification/3a/README.md)
and [independent review](../docs/verification/3a/review.md).

**Input:** 2B. **Output:** active, folder and Trash views with consistent behaviour.

- [x] Migrate Folder and its optional note relationship. Enforce per-owner case-insensitive name uniqueness and the folder quota. Add create/rename/delete and move/unfile actions; verify the destination owner on the server.
- [x] Add soft delete, read-only Trash, restore and confirmed permanent deletion from Trash only. Preserve contents and folder on restore when possible. Keep trashed notes hidden from normal lists and search.
- [x] Update the client to use these APIs. Flush pending edits before a move/trash action. Make the full-quota message actionable; deleting a folder never frees a note slot.
- [x] **Exit check:** move → trash → delete original folder → restore finds the original text in No folder. Verify that A cannot move a note to B's folder or restore/delete B's record. Check both live and trashed notes after folder deletion and verify stale versions cannot reverse that change.

### 3B — One-click isolated guest demo

Evidence: [3B local, CI and hosted acceptance](../docs/verification/3b/README.md)
and [independent review](../docs/verification/3b/review.md).

**Input:** 3A features and 1C admission/cleanup. **Output:** guests use the same application APIs as registered users.

- [x] Add guest admission to the existing cleanup, pool and session code. Atomically allocate a guest, seed three fictional notes in two folders and issue a session. Failures leave no partial workspace. Guests cannot set a password or use registered-account settings.
- [x] Bind “Try demo”, temporary-workspace banner, expiry time and “End demo”. Prevent double submission. Ending a guest deletes only that guest's data; leaving the browser triggers no deletion promise.
- [x] Exercise expiry without waiting in real time. Check cleanup twice, a delayed cleanup, an expired account at capacity, and a full registered pool with guest slots remaining. Concurrent creations cannot exceed either pool; when a pool is full, show a useful capacity message.
- [x] **Exit check:** two fresh browser contexts receive distinct workspaces. Editing or ending one leaves the other intact. Reload preserves the active guest's work. Signing in cannot resurrect an expired account.

### 3C — Finish the interface and rehearse the demo

Evidence: [3C rehearsals and screenshots](../docs/verification/3c/README.md) and
[independent review](../docs/verification/3c/review.md).

**Input:** 3B. **Output:** the entire release demonstration is usable without instructions.

- [x] Rehearse the opening demo journey on a 1440×900 desktop and 390×844 mobile viewport. Inspect the assembled interface, including realistic long titles, empty folders, Trash, full quota and failed save. Adjust spacing, wrapping and control placement.
- [x] Navigate the whole journey by keyboard, including toolbar, dialogs and focus return after deletion. Check labels, contrast, touch targets and status announcements. Ensure the mobile Back action honours pending saves.
- [x] Keep Chromium CI for the critical account/writing and guest/organisation journeys. Do a manual smoke test in a second browser or on an actual phone; record which device/browser was used. Do not duplicate backend permission permutations in browser tests.
- [x] **Exit check:** ask the owner to try the hosted demo; record observations and fix blocking UX problems. Capture sample-data screenshots that also explain the project when hosting is asleep.

### 4A — Review security and collect evidence

**Input:** assembled release candidate. **Output:** a short assessment tied to a commit and actual test results.

- [x] Run the API suite on Postgres, editor tests, Chromium journeys, lint/type/build checks, dependency audits (pip-audit against locked dependencies and npm audit), Git history secret scan (Gitleaks) and Django deployment checks with representative production settings. Introduce the relevant audits as dependencies are added; this step verifies the final commit.
- [x] Write a one-page threat model: assets, browser/server/database boundaries, which controls enforce privacy and which risks remain. Trace one note read and one write from session to ownership check to database. Record how anonymous CSRF is handled and where rich text is validated.
- [x] Have an independent reviewer inspect the implementation and evidence for cross-account access, unsafe editor content, data loss, session expiry and sensitive logging. Verify live cookie/host settings and inspect sanitised logs. Do not publish private notes, credentials, session cookies or unredacted browser traces.
- [x] **Exit check:** fix confirmed material findings, add regression tests where appropriate and rerun affected checks. Record results, limitations and reasons for any accepted finding. Optional static or passive scans do not replace these tests or block release just because they have not been added.

[Assessment and check results](../docs/verification/4a/README.md) · [Threat model](../docs/verification/4a/threat-model.md) · [Independent review](../docs/verification/4a/review.md)

### 4B — Release and hand the project to a reviewer

**Input:** 4A candidate and resolved material findings. **Output:** v0.1.0 and a reproducible demonstration.

- [x] Verify the README from a clean checkout: purpose, actual stack, sample-data screenshots, free hosted URL/cold-start note, single-command Compose setup, test commands and security limitations. Describe the earlier hobby project and date this rebuild accurately.
- [x] Deploy the reviewed SHA; verify persistence across redeploy. From a clean browser run the opening demo and end the guest session. Confirm anonymous and signed-in error responses are safe and useful. Confirm local setup works even when hosting is unavailable.
- [x] Have a fresh final reviewer compare the running app, threat model and tests with this plan.
- [x] **Exit check:** tag the accepted commit v0.1.0; record SHA, demo URL, checks, known limitations and backlog in the release. Repository visibility remains the owner's decision. If private, arrange reviewer access or supply the demo and walkthrough; never imply a private source link is publicly viewable.

[Release verification and reviewer walkthrough](../docs/verification/4b/README.md) · [v0.1.0 release](https://github.com/ver1812/personal-notes-demo/releases/tag/v0.1.0)

## PR handoff for the next implementer

> Read guidance.md and plan/plan.md. Implement increment **[ID]** only. Check the predecessor's PR and current branch first. Follow the shared contracts, execute the steps in order, and run the exit check against the actual result. If an external dependency is unavailable, finish independent local work and identify exactly which verification remains open. Report the issue/branch/commit, changed behaviour, commands and results, one way I can try it, and what the next increment can rely on. Leave later features and unverified boxes untouched.

For a review, give the reviewer the increment ID, diff, commit and check results. Ask for concrete defects and the smallest fix. Resolve material issues before merging; keep routine review in the PR. Check boxes when backed by evidence. Use free CI allowances; if branch protection or scanners require a paid plan, keep the same review discipline manually.

## Review decisions

| Decision | Reason |
| --- | --- |
| Keep the Python/React architecture, real guest workspaces, folders, Trash and formatted editor | These make a useful product and exercise the same backend a reviewer is evaluating. Favourites can wait. |
| Drop pagination; retain server search | At 25 notes including Trash there is no second page. Searching only the summaries in the browser would miss body matches. |
| Retain conditional saves; drop “save conflict as new note” | Two tabs can lose work without version checks. Copy/reload works even at quota without a merge system. |
| Keep 24-hour guests and disclosed 30-day temporary registrations; split admission pools | Matches the free-demo agreement. Registered sign-ups should not consume all visitor slots. |
| Deploy early and clean up on use | Verify the actual host rather than discovering proxy/TLS/memory issues at release. One cleanup routine avoids CI maintenance secrets. |
| Keep targeted tests and independent reviews; remove repeated gates and model assignments from this file | The goal is evidence the owner can explain. Extra scanners, browser matrices and process documents are optional. |
