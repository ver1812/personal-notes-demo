# Personal Notes Demo — Base Application Implementation Plan

## 1. Purpose, scope and agreed decisions

Build a polished personal notes web application that demonstrates full-stack development, secure application design, testing and a disciplined GitHub workflow.

This is a **portfolio demonstration hosted entirely on free services**. It is intended to provide working code and evidence of engineering decisions for interviews.

This is the implementation plan for independent review. Application implementation has not started.

**Existing project**

- Repository: `ver1812/personal-notes-demo`, currently private.
- Planning issue: **#1 — planning out the base application**.
- Planning branch: `codex/1-planning-base-application`.
- Existing documents: `README.md` and `guidance.md`.
- `guidance.md` describes the development process; `plan/plan.md` will specify the application and implementation work.

**Version-one scope**

| Area | Agreed behaviour |
|---|---|
| Accounts | Username/password sign-up, sign-in, sign-out, password change and account deletion |
| Privacy | Each account can access only its own notes and folders |
| Demo access | “Try demo” creates a separate temporary workspace with sample notes |
| Notes | Create, edit, search, favourite, move to trash, restore and permanently delete |
| Editor | Headings, bold, italic, bulleted/numbered lists and links |
| Organisation | One level of folders; a note belongs to at most one folder |
| Interface | Crisp neutral styling, light theme, responsive desktop/mobile layouts |
| Storage | PostgreSQL with persistence across application restarts |
| Retention | Guest workspaces expire after 24 hours; registered accounts expire after 30 days without signing in |
| Hosting | Free services only; cold starts and free-tier availability limits are acceptable |

**Deferred**

End-to-end encryption, credential storage, two-factor authentication, email verification/recovery, social login, collaboration, sharing links, attachments, tags, nested folders, version history, offline editing, dark mode and native applications.

Do not build infrastructure for deferred features. End-to-end encryption will require a separate design and migration assessment.

**Security promise**

The application enforces private workspaces through server-side authentication and ownership checks. The application server and authorised database operators can read notes. Version one must not claim end-to-end encryption, zero-knowledge storage or professional security certification.

---

## 2. Product behaviour and interface

### Entry and accounts

- `/` is a compact entry page with the application name, short description, **Try demo**, **Sign in** and **Create account**.
- Explain before entry that this is a portfolio demo, data is temporary, and users should use sample content.
- Sign-up requires a username, password and password confirmation.
- Usernames are case-insensitive, stored in lowercase, and contain 3–30 ASCII letters, numbers or underscores.
- Reserve the `demo_` prefix for generated guest accounts.
- Successful sign-up signs the user in and opens an empty workspace with a clear “Create your first note” action.
- Successful sign-in opens All notes.
- Login errors use a generic message; sign-up may report that a username is unavailable.
- Explain that forgotten passwords cannot be recovered in this version.
- Settings provide password change, account deletion, retention information and sign-out.
- Password change requires the current password and signs the user out after success. Existing sessions become invalid.
- Account deletion requires the current password and explicit confirmation; associated notes and folders are deleted.

### Guest workspaces

- “Try demo” creates a guest account with an unusable password and a fresh authenticated session.
- Seed that account with three fictional sample notes and two folders.
- Every guest gets their own records. Never use a shared editable demo account.
- Display a small “Demo workspace” banner with the expiration time and **End demo** action.
- Guests can use the same note and folder features as registered accounts.
- Ending the demo deletes that guest workspace and signs out.
- Closing the browser does not promise immediate deletion; the workspace expires after 24 hours.
- Guest-to-registered account conversion is deferred. End the demo before creating a regular account.

### Notes and folders

- New notes start as an empty document, displayed as **Untitled note** until named.
- A note contains a title, formatted body, optional folder, favourite flag and timestamps.
- All notes and Favourites exclude trashed notes.
- Default ordering is most recently updated first, with a stable secondary order.
- Search matches titles and plain text extracted from note bodies.
- Search applies within the selected view or folder; Trash search searches only trashed notes.
- Use a short debounce for search and paginate results in batches of 25.
- Folder names are trimmed, 1–60 characters and unique per user ignoring case.
- A note can belong to one folder or no folder.
- Deleting a folder moves its notes to **No folder**. It never deletes the notes.
- Trash preserves a note’s body, favourite flag and folder relationship.
- Trashed notes are read-only until restored.
- If the original folder has been deleted, restoration places the note in No folder.
- Permanent deletion is available only from Trash and requires confirmation.
- Trashed notes remain until permanently deleted or the account expires; no separate trash-retention system in version one.

### Saving and failure handling

Use autosave with a visible state: **Unsaved changes**, **Saving…**, **Saved**, or **Couldn’t save**.

- Save approximately 800 milliseconds after typing stops.
- Allow only one save request in flight per note; queue subsequent edits.
- A response for an older edit must not replace newer text in the editor.
- On a failed save, retain the draft in memory and provide Retry.
- Before switching notes or navigating away, finish saving or offer explicit discard/cancel choices.
- Warn before closing/reloading a tab with unsaved changes. Do not claim this can prevent every browser or device failure.
- Keep drafts out of `localStorage`, IndexedDB and service-worker caches.
- Detect conflicting edits from another tab using note versions.
- On conflict, preserve the local draft and offer **Reload saved note** or **Save draft as a new note**. Never silently overwrite another version.
- On session expiry, freeze saving and explain that sign-in is required. Allow the user to copy unsaved text before leaving.
- Clear account-specific frontend state on sign-out or account change.

### Visual specification

Use the working product name **Personal Notes**.

- White editor surface, very light grey application background, dark slate text and blue accents.
- System fonts; no external font service.
- Thin borders, restrained shadows and consistent spacing.
- Clear labels and familiar icons; avoid decorative dashboards and unnecessary statistics.
- A small editor toolbar rather than a complex block editor.

Desktop layout:

```text
┌──────────────────┬─────────────────────┬────────────────────────────────┐
│ Personal Notes   │ Search notes…       │ Note title                     │
│                  │                     │ Folder · Favourite · More      │
│ All notes        │ + New note          │                                │
│ Favourites       │                     │ Formatting toolbar             │
│                  │ Note title          │                                │
│ Folders      +   │ Preview text…       │ Spacious writing area          │
│   Personal       │ Updated recently    │                                │
│   Projects       │                     │                                │
│                  │ Another note        │                                │
│ Trash            │ Preview text…       │                                │
│                  │                     │                                │
│ Account/settings │                     │ Saved                          │
└──────────────────┴─────────────────────┴────────────────────────────────┘
```

- At wide desktop widths, use a roughly 220-pixel sidebar, 300-pixel note list and flexible editor.
- At tablet widths, collapse navigation into a drawer.
- On phones, show the note list and editor as separate views with a clear back action.
- Give the writing area a readable maximum width.
- Provide distinct empty, loading, error, expired-session and capacity-limit states.
- Support keyboard navigation, visible focus, labelled controls and accessible dialogs.
- Keep destructive actions outside the main writing path.

---

## 3. Technical architecture and contracts

### Stack

| Layer | Choice |
|---|---|
| Backend | Python 3.13, Django 5.2 LTS, Django REST Framework |
| Frontend | React 19, TypeScript, Vite, React Router |
| Styling | Tailwind CSS and selected shadcn/ui components |
| Editor | Tiptap 3 open-source extensions only |
| Server state | TanStack Query |
| Database | PostgreSQL 17 |
| Backend tests | pytest and pytest-django |
| Frontend tests | Vitest and React Testing Library |
| Browser tests | Playwright |
| Packaging | One application Docker image; Docker Compose for local development |
| Deployment | Render Free web service and Neon Free PostgreSQL |

Django 5.2 LTS currently receives extended support through April 2028. Use its latest security patch when implementation starts. Pin compatible dependency versions in lockfiles; do not install preview releases. [Django support schedule](https://www.djangoproject.com/download/)

Use `uv` for Python dependency management and npm for frontend dependencies. Commit both lockfiles and pin the Node 24 runtime.

### Application shape

- One repository containing the frontend, backend and documentation.
- One Django project, with accounts and notes as the primary application modules.
- One PostgreSQL database.
- One production web service serves the compiled React application and REST API from the same origin.
- Use Gunicorn for Django and WhiteNoise for compiled static assets.
- Use a multi-stage Docker build: build the frontend, then package it with the Python application.
- In development, Vite proxies API requests to Django.
- Use PostgreSQL in local development and integration tests.
- No Redis, Celery, Kubernetes, microservices, separate frontend hosting or always-running background worker.
- Unknown API routes return API errors, not the React HTML page.

### Data model

| Entity | Required information |
|---|---|
| User | Django password/authentication fields, normalised username, guest flag, creation time and expiration time |
| Folder | UUID, owner, name and timestamps |
| Note | UUID, owner, optional folder, title, validated editor JSON, derived plain text, favourite flag, trash timestamp, version and timestamps |

Additional implementation requirements:

- Create a custom Django user model before the first migration.
- Use Django’s database-backed sessions.
- Set ownership from the authenticated user, never from request data.
- Validate that a note’s folder belongs to the same user.
- Treat derived plain text, ownership, timestamps and versions as server-controlled.
- Increment note versions atomically on mutations.
- Index owner/view/order fields used by list queries.
- Use ORM substring search for this bounded demo; no search service or full-text-search infrastructure is required.

### Editor content

Persist Tiptap JSON rather than arbitrary HTML. Tiptap documents JSON as its recommended persistence format. [Tiptap persistence documentation](https://tiptap.dev/docs/editor/core-concepts/persistence)

The supported document schema contains:

- Document, paragraph, text and hard-break nodes.
- Level-two and level-three headings.
- Bullet lists, ordered lists and list items.
- Bold, italic and link marks.

The server must validate structure, permitted attributes, size and nesting. Reject unsupported nodes and attributes.

- Allow only absolute `https://` and `http://` links.
- Render external links with `noopener noreferrer`.
- Exclude images, embeds, scripts, raw HTML, arbitrary styling and file uploads.
- Strip unsupported formatting when pasting into the editor.
- Use the configured editor schema to render content; do not introduce raw-HTML rendering.
- Derive searchable plain text on the server after validation.
- Maintain shared test fixtures covering valid and malicious documents to keep frontend and backend behaviour aligned.

### API surface

Use the `/api/` prefix and JSON requests/responses.

| Area | Endpoints |
|---|---|
| Session bootstrap | `GET /api/auth/csrf/`, `GET /api/auth/session/` |
| Accounts | `POST /api/auth/signup/`, `POST /api/auth/login/`, `POST /api/auth/logout/` |
| Account settings | `POST /api/auth/change-password/`, `DELETE /api/auth/account/` |
| Guest demo | `POST /api/auth/demo/`, `POST /api/auth/demo/end/` |
| Notes | `GET/POST /api/notes/`, `GET/PATCH /api/notes/{id}/` |
| Trash actions | `POST /api/notes/{id}/trash/`, `POST /api/notes/{id}/restore/`, `DELETE /api/notes/{id}/` |
| Folders | `GET/POST /api/folders/`, `PATCH/DELETE /api/folders/{id}/` |
| Health | `GET /api/health/` |

Contract details:

- The notes list accepts view, folder, search and page parameters.
- Note lists return summaries rather than every formatted body.
- Session bootstrap returns authentication state, account type and expiration information, without credentials.
- Use stable error codes alongside readable messages and field errors.
- Return the same `404` response for nonexistent and other users’ note/folder identifiers.
- Use `429` for rate limits and include a retry indication.
- Return a clear capacity error when an account or workspace limit is reached.
- Note mutation requests send the current version through `If-Match`; return `412` for stale versions and `428` when the precondition is missing.
- A stale mutation must leave the database unchanged.
- Generate an OpenAPI document with `drf-spectacular`, including examples for the important errors and version checks.

---

## 4. Security, retention and resource controls

### Authentication and sessions

- [ ] Use Django authentication and password hashing; do not implement custom cryptography.
- [ ] Use Django’s Argon2 password hasher with its supported defaults.
- [ ] Require passwords of 15–128 characters; allow spaces and Unicode.
- [ ] Enable common-password and username-similarity checks.
- [ ] Avoid arbitrary uppercase/symbol composition rules.
- [ ] Use secure, HttpOnly session cookies with `SameSite=Lax` in deployment.
- [ ] Give registered sessions a fixed 12-hour maximum lifetime.
- [ ] Give guest sessions a lifetime no longer than their workspace’s remaining 24 hours.
- [ ] Rotate the session on authentication and invalidate it on sign-out.
- [ ] Protect every state-changing endpoint against CSRF, including anonymous sign-up, login and demo creation.
- [ ] Reacquire the CSRF token after authentication.
- [ ] Keep authentication tokens out of browser persistent storage.

DRF’s session authentication does not automatically enforce CSRF on anonymous requests. Login and other anonymous state-changing endpoints need explicit protection and corresponding tests. [DRF authentication documentation](https://www.django-rest-framework.org/api-guide/authentication/)

### Ownership and content safety

- [ ] Scope all note and folder querysets to the authenticated user before lookup or filtering.
- [ ] Apply ownership checks to lists, searches, favourites, trash, restore, deletion and folder reassignment.
- [ ] Reject attempts to assign owners or mutate server-controlled fields.
- [ ] Test object access through direct API requests.
- [ ] Validate rich-text documents and link schemes on the server.
- [ ] Configure HTTPS, allowed hosts, secure cookies, security headers and a Content Security Policy.
- [ ] Disable Django debug output and public administrative/browsable API interfaces in deployment.
- [ ] Return `Cache-Control: no-store` for authentication and private API responses.
- [ ] Keep note bodies, titles, search queries, passwords, cookies and tokens out of application/access logs.
- [ ] Log request identifiers, route patterns, status codes and sanitised operational errors.

The threat model covers anonymous visitors, one user attacking another, malicious note content, forged requests, password guessing and accidental secret exposure. It documents compromised servers/devices and large-scale denial of service as limitations.

### Abuse and storage limits

Use modest limits appropriate to a demonstration:

- Maximum 100 active accounts across registered and guest accounts.
- Maximum 25 notes per account, including Trash.
- Maximum 10 folders per account.
- Maximum 200 characters per note title.
- Maximum 10,000 text characters and 64 KiB of editor JSON per note.
- Maximum 200 characters per search query.
- Bound document nesting, node count and total request size.

Enforce account/note/folder limits transactionally so simultaneous requests cannot bypass them.

For authentication:

- Use `django-axes` with database-backed tracking.
- Temporarily block repeated failed sign-ins for the same username/IP combination after five failures, with a 15-minute cooldown.
- Apply additional coarse request limits to login, sign-up, demo creation and password verification.
- Start with three sign-ups and five new demo workspaces per IP per hour.
- Resolve client addresses only through the hosting platform’s verified proxy behaviour.

Use DRF throttling for coarse usage controls, not as proof of brute-force or denial-of-service protection; its documented limitations must appear in the security notes. [DRF throttling documentation](https://www.django-rest-framework.org/api-guide/throttling/)

### Retention and cleanup

- Guest expiration is fixed at creation time plus 24 hours.
- Registered account expiration is set to 30 days after registration and refreshed on successful sign-in.
- An already-expired account cannot be revived by signing in.
- Check expiration before granting access, even when a session cookie remains valid.
- Expiration denies access immediately; physical deletion happens during the next successful cleanup.
- Show this distinction in the retention explanation.
- Provide an idempotent management command that removes expired accounts and their related data, clears expired sessions and prunes stale rate-limit records.
- Run cleanup on application startup and through a small daily GitHub Actions maintenance workflow.
- Keep maintenance secrets isolated from pull-request/test workflows.
- If scheduled cleanup fails or is delayed, access still expires correctly and account/storage limits remain enforced.

---

## 5. Ordered implementation milestones

Every milestone uses a branch and pull request. Each checklist item represents work still to be completed.

### M0 — Finalise and review the plan

**Primary model:** Astra.

- [x] Save the agreed specification as `plan/plan.md` on the planning branch when leaving Plan mode.
- [x] Update README status and link the plan.
- [ ] Review the desktop/mobile layout and product behaviour with the project owner.
- [ ] Obtain one independent plan review using the same brief and exact file version.
- [ ] Record accepted, rejected and deferred feedback with reasons.
- [ ] Resolve material inconsistencies before implementation.
- [ ] Merge the planning pull request and complete issue #1.
- [ ] Create implementation issues corresponding to M1–M7.

**Completion evidence:** reviewed plan, reconciled findings and linked GitHub issues. No application implementation belongs in M0.

### M1 — Repository foundation and reproducible setup

**Primary model:** Sol.

- [ ] Scaffold Django, React and PostgreSQL development services.
- [ ] Add dependency manifests and lockfiles.
- [ ] Create the custom user model before initial migrations.
- [ ] Add `.gitignore`, a safe environment-variable example and concise agent instructions.
- [ ] Build the multi-stage application image and same-origin routing.
- [ ] Add health checks and validate missing configuration with readable startup errors.
- [ ] Add formatting/linting, TypeScript checking and initial test commands.
- [ ] Add a basic GitHub Actions workflow using standard Linux runners.
- [ ] Add the visual tokens and a static application shell.
- [ ] Show the rendered shell at desktop and mobile sizes before expanding the interface.

**Acceptance**

- A fresh checkout can start locally from documented commands.
- PostgreSQL data survives container restarts.
- The production image serves the frontend and API correctly.
- API/static-file errors do not incorrectly return the React shell.
- No credentials or real personal data are committed.

### M2 — Accounts and session security

**Primary model:** Sol; separate security review before merge.

- [ ] Implement username normalisation and validation.
- [ ] Implement sign-up, sign-in, sign-out and session bootstrap.
- [ ] Build accessible authentication forms with helpful validation.
- [ ] Implement CSRF handling, secure session configuration and expiry checks.
- [ ] Implement password change and account deletion.
- [ ] Add failed-login tracking and account-entry rate controls.
- [ ] Add automated tests for successful and rejected authentication flows.
- [ ] Test session invalidation and missing/invalid CSRF tokens.
- [ ] Ensure invalid credentials do not reveal whether an account exists.

**Acceptance**

A user can create an account, sign in, sign out and change their password. Forged requests and expired sessions cannot access protected operations.

### M3 — First complete private-note flow

**Primary model:** Sol.

- [ ] Implement the Note model, serializers and ownership-scoped endpoints.
- [ ] Define and validate the supported editor document schema.
- [ ] Integrate the minimal Tiptap editor.
- [ ] Build note creation, list, retrieval and editing.
- [ ] Implement autosave and explicit save states.
- [ ] Add atomic version checks and conflict handling.
- [ ] Enforce note/title/content limits.
- [ ] Add the first complete browser test: sign up → create → edit → reload → see saved content.
- [ ] Add two-account tests for every implemented operation.
- [ ] Test failed requests, edits made during saving and concurrent edits from two tabs.

**Acceptance**

The application can demonstrate one working end-to-end feature. Notes persist, other accounts cannot access them, and failed or conflicting saves do not silently lose the current draft.

### M4 — Organisation, trash and isolated demo access

**Primary model:** Sol.

- [ ] Add folder creation, renaming, deletion and note movement.
- [ ] Add favourites and bounded text search.
- [ ] Add paginated lists.
- [ ] Implement trash, restore and permanent deletion.
- [ ] Ensure deleting folders preserves their notes.
- [ ] Add isolated guest-account creation with sample records.
- [ ] Add the demo banner and End demo behaviour.
- [ ] Add expiration and idempotent cleanup.
- [ ] Add global account and per-account capacity checks.
- [ ] Test ownership across folders, filters, search, trash and restoration.
- [ ] Test two simultaneous guest workspaces and time-based expiry.

**Acceptance**

All agreed note features work. Guest workspaces are independent, folder deletion never deletes notes, and expired workspaces remain inaccessible even before cleanup runs.

### M5 — Interface polish and accessibility

**Primary model:** Sol; Terra can assist with visual inspection.

- [ ] Complete the chosen three-area desktop layout.
- [ ] Implement tablet navigation and mobile list/editor views.
- [ ] Finish empty, loading, error, quota and expiry states.
- [ ] Review editor toolbar behaviour and pasted content.
- [ ] Add keyboard shortcuts for search, new note and formatting where they do not conflict with browser behaviour.
- [ ] Verify focus management for dialogs, drawers and navigation.
- [ ] Implement clear unsaved-change handling.
- [ ] Review contrast, touch targets, readable typography and labels.
- [ ] Run browser checks at approximately 1440×900 and 390×844.
- [ ] Capture screenshots and obtain visual feedback.
- [ ] Test Chromium and Firefox automatically, with a WebKit smoke check before release.

**Acceptance**

The application is usable by keyboard and on a phone. Layouts do not overflow, controls remain discoverable, and saving/error feedback is understandable.

### M6 — Security checks and independent assessment

**Primary model:** Sol for fixes; separate reviewer for investigation.

- [ ] Add Semgrep Community Edition checks for Python/Django and TypeScript/React using reviewed, pinned rule versions.
- [ ] Add `pip-audit` and npm dependency auditing.
- [ ] Add Gitleaks scanning, including repository history.
- [ ] Run Django deployment checks against deployment settings.
- [ ] Complete the security regression scenarios in Section 6.
- [ ] Run an OWASP ZAP baseline scan against a disposable local deployment.
- [ ] Record what the baseline scan did and did not cover; authenticated flows are tested separately.
- [ ] Review every finding, distinguishing confirmed issues from false positives.
- [ ] Fix confirmed material issues and add regression tests.
- [ ] Document any justified suppression with a reason and review date.
- [ ] Complete a short threat model and security assessment with evidence.

**Acceptance**

Required checks pass, there are no unresolved confirmed high-severity issues, and each remaining finding has a documented disposition. Passing scanners is not described as proof that the application is secure.

### M7 — Free deployment and portfolio release

**Primary model:** Sol for deployment; Astra for final assessment.

- [ ] Recheck provider free-tier terms before creating resources.
- [ ] Configure Neon Free PostgreSQL and a Render Free web service.
- [ ] Keep paid upgrades and billable overages disabled; verify relevant account budget controls.
- [ ] Configure secrets through provider settings.
- [ ] Use the provider’s documented TLS settings for database connections.
- [ ] Build from a reviewed commit with passing checks.
- [ ] Apply migrations before starting the application; fail the deployment if migrations fail.
- [ ] Start with one Gunicorn worker and two threads, then verify memory use during authentication and normal editing.
- [ ] Configure daily cleanup with a workflow available only from trusted repository code.
- [ ] Verify HTTPS, cookies, headers, host restrictions and debug settings on the actual deployment.
- [ ] Verify persistence across a restart/redeploy and test a cold start.
- [ ] Run a small hosted smoke test using disposable test accounts.
- [ ] Have a fresh Astra review assess the final commit, application, security notes and test evidence.
- [ ] Fix material findings and rerun affected checks.
- [ ] Finish README setup instructions, screenshots, demo link and known limitations.
- [ ] Tag the accepted commit as `v0.1.0`.

**Acceptance**

A reviewer can open the hosted demo, enter an isolated workspace and use the agreed features. The same application can be reproduced locally.

Render’s free service currently sleeps after 15 minutes without traffic and has an ephemeral filesystem. Neon’s free plan currently has no time limit. Use Neon for persistence; Render’s free PostgreSQL offering expires after 30 days and is unsuitable for this plan. [Render free-tier documentation](https://render.com/docs/free), [Neon pricing](https://neon.com/pricing)

If a free provider becomes unavailable or demands a paid plan, preserve the locally runnable release and revise the hosting step. Do not silently switch to a paid service.

---

## 6. Required verification scenarios

These scenarios form the acceptance checklist across milestones. Tests must verify observable behaviour rather than duplicate implementation details.

| Area | Required evidence |
|---|---|
| Authentication | Valid/invalid credentials, duplicate normalised usernames, password validation, sign-out and password-change invalidation |
| CSRF | Missing/invalid tokens rejected for login, sign-up, demo creation and authenticated mutations |
| Account separation | Two registered accounts and two guest accounts cannot read or mutate each other’s notes or folders |
| Indirect access | Search, pagination, favourites, folder assignment, Trash and restore never expose another user’s records |
| Rich text | Script elements, unsafe URL schemes, unsupported attributes, malformed/deep/oversized JSON cannot execute or bypass validation |
| Saving | Persistence after reload, delayed responses, failed requests, rapid edits and stale-version conflicts |
| Organisation | Folder deletion preserves notes; restoration works after the original folder is removed |
| Destruction | Active notes cannot be permanently deleted through the Trash-only operation; account deletion removes associated data |
| Limits | Note/folder/account limits resist simultaneous requests; throttling behaves as documented |
| Retention | Boundary-time expiry, expired sessions, delayed cleanup and repeated cleanup runs |
| User experience | Keyboard operation, accessible dialogs, mobile navigation and useful empty/error states |
| Deployment | Clean setup, migrations, same-origin routing, HTTPS settings, no debug leaks, restart persistence and free-tier cold start |

Additional requirements:

- Use PostgreSQL for database integration tests, including concurrency cases.
- Exercise critical authentication and ownership paths through actual HTTP requests.
- Test malformed input by bypassing the frontend.
- Keep automated tests deterministic; use controlled time for expiry checks.
- Scan screenshots, traces and reports for credentials or sensitive data before retaining them.
- Report commands, commit SHA, results and any checks that could not be executed.
- Do not substitute a coverage percentage for the scenarios above.

---

## 7. GitHub workflow and implementer handoff

Follow `guidance.md` throughout.

- [ ] Begin each milestone from current `main` on a `codex/…` branch.
- [ ] Read the relevant plan section and current repository before editing.
- [ ] Keep commits small and describe the actual change.
- [ ] Keep each pull request focused; split a milestone into multiple PRs when necessary.
- [ ] Include the problem, resulting behaviour, validation and limitations in PR descriptions.
- [ ] Require a separate review of the actual diff and test evidence before merging.
- [ ] Update plan checkboxes only when their acceptance criteria have evidence.
- [ ] Record necessary changes to the plan rather than silently diverging.
- [ ] Ask the project owner to try completed flows and explain the significant implementation decisions to them.
- [ ] Escalate architectural or security uncertainty to Astra rather than adding speculative infrastructure.

Use free security tools while the repository is private. GitHub’s private-repository CodeQL scanning requires an eligible paid security arrangement, so it is not a required check here. Keep Actions within the account’s included allowance; use short artifact retention and cancel superseded runs. [GitHub CodeQL availability](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/private-repository-enablement), [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

If branch protection is unavailable on the current free/private repository setup, follow the PR/check workflow manually. Do not purchase a plan to satisfy this document. Repository publication is a separate owner decision.

**Suggested implementation prompt**

> Read guidance.md and plan/plan.md, inspect the current repository, and implement milestone M[number]. Follow its scope, contracts and acceptance criteria. Add meaningful tests as you implement. Run the required checks and inspect the rendered interface where relevant. Do not expand into later milestones. Report changes, validation evidence, remaining issues and any proposed plan changes. Do not mark a task complete without evidence.

**Suggested independent-review prompt**

> Review this milestone against plan/plan.md and its acceptance criteria. Inspect the code and available test evidence. Prioritise correctness, account isolation, authentication, data loss, unsafe content handling and unnecessary complexity. Report actionable findings with locations, impact and reproduction steps where possible. Separate confirmed defects from questions. Do not invent findings to fill a quota or propose unrelated features.

---

## 8. Definition of done

Version `v0.1.0` is complete when:

- [ ] All agreed account, note, folder and demo flows work.
- [ ] Ownership and security boundaries have automated regression tests.
- [ ] Saving, expiry and error behaviour match this plan.
- [ ] The interface has been inspected on desktop and mobile.
- [ ] Required CI and security checks pass.
- [ ] Independent findings have been resolved or explicitly documented.
- [ ] The free hosted demo works and local setup is reproducible.
- [ ] README, screenshots, API documentation and security notes reflect the actual implementation.
- [ ] The project owner can explain the architecture and demonstrate its main protections.
- [ ] A release tag points to the reviewed commit.

The portfolio description must reflect the rebuild’s actual dates, implemented features and verified protections. Future capabilities remain in the backlog until they have their own implementation and evidence.
