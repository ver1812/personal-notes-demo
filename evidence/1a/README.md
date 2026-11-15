# Increment 1A evidence — 15 November 2026

Issue: [#3](https://github.com/ver1812/personal-notes-demo/issues/3). Branch: `codex/3-local-skeleton`, based on merged planning PR #2 / main `d0e4f9e`.

Executed locally on macOS/Apple Silicon with Docker Desktop running Linux containers. This is the local skeleton only. No hosting, account endpoints or authentication flow has been implemented. Independent review remains required before merge.

| Check | Executed result | Evidence |
| --- | --- | --- |
| Single-command start | `docker compose up --build --wait`; both services healthy; initial migrations applied | [Build/start](local-start.log), [startup migrations](migrations.log) |
| Backend | `docker compose exec -T app .venv/bin/python backend/manage.py test core --verbosity 2`; 4 tests passed against Postgres, including missing API GET/POST with CSRF enforcement | [Test output and migration-drift check](backend.log) |
| Python lint/format | `ruff check .`, `ruff format --check .`; passed | [Lint output](lint.log) |
| Frontend | Fresh `npm ci`, `npm run check`, `npm run build`, `npm audit --audit-level=high`; passed, zero reported vulnerabilities | [Frontend output](frontend.log) |
| Full exit check | `python3 scripts/exit_check.py`; passed in its own empty database/project | [Complete build and exit results](exit-check.log) |
| Rendered shell | Chrome, emulated 1440×900 desktop and 390×844 mobile; shell rendered, new-note placeholder disabled, no horizontal overflow | [Browser metrics](browser.log), images below |
| Git history secret scan | Gitleaks 8.30.0; no leaks found | [Scan output](secrets.log) |

The exit check builds without cache; verifies migrations, JSON health, entry HTML at `/`, `/workspace/notes` and `/workspace/trash`, real built JS/CSS responses, missing API JSON 404, missing asset 404 and an unknown SPA 404. It writes an internal custom-user fixture with an unusable password, runs Compose `down` and `up --wait`, then retrieves the same record. Finally it removes that isolated project's disposable volume. This proves persistence without implementing registration or notes prematurely.

Pinned runtime: Python 3.13.18, Django 5.2.19, DRF 3.18.3, Postgres 17.12, Node 24.22.3, React 19.3.1, Vite 8.3.8. Runtime/database image digests and dependency lockfiles are committed. Django 5.2.19 is the [November 2026 security patch](https://www.djangoproject.com/weblog/2026/nov/03/security-releases/). Query/editor/component dependencies will be added when their behavior is implemented rather than imported without use in the shell.

The documented unprivileged `notes-checks` image was also built and its lint/format commands passed. Source-only backend tests pass without a compiled SPA; their entry-document fixture uses Django settings overrides.

The Linux workflow separately runs Postgres backend checks, Python lint/format, TypeScript/build/audit and full-history secret scanning. All jobs have `contents: read` and only disposable local database credentials; no deployment or production secrets. Remote CI status is reported in the implementation PR, not inferred from local results.

## Desktop

![Desktop workspace shell at 1440×900](desktop.png)

## Mobile

![Mobile workspace shell at 390×844](mobile.png)

The narrow shell shows the list and labelled view selector; the future editor journey is not simulated. Disabled search/new-note controls and preview text make the boundary explicit. These images are ready for owner feedback, not evidence that note creation or saving works.

To recapture, start an isolated headless Chrome with `--remote-debugging-port=9223 --remote-allow-origins='*' --user-data-dir=/tmp/notes-shell-capture` while the normal Compose app serves port 8000, then run `node scripts/capture_shell.mjs` with Node 24. A Node container can use `CDP_HOST=host.docker.internal`. Close the temporary browser afterward.

Next increment 1B may rely on the multi-stage image, startup migrations, health endpoint and explicit SPA/API/asset routing. Hosting/proxy/TLS settings and all account/session controls remain future work. The user must review 1A before it is merged.
