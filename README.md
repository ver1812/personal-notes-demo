# Personal Notes Demo

For the current milestone state and restart instructions, read [Status.md](Status.md).

A security-focused Python/full-stack portfolio project. Increment 1C adds registered accounts, database sessions and account settings to the Django/Postgres application and React workspace shell. Increment 2A adds the private, validated notes API; 2B adds the writing interface, search, autosave and recovery. Use fictional sample data only. The account flows are hosted on Render Free with Neon Free Postgres; see the milestone evidence below. The account/session implementation has passed independent implementation review; see its recorded findings and fixes.

## Repository layout

```text
backend/
  manage.py            Django command entry point
  src/
    accounts/          Custom user and migrations
    config/            Django settings, URLs and WSGI
    core/              Health endpoint and backend tests
    notes/             Private notes, validation and ownership tests
frontend/
  src/                 React components and styles
scripts/               Local verification and screenshot tools
shared/                Editor document contract fixtures
docs/verification/     Milestone evidence and screenshots
docs/deployment/       Deployment and verification runbook
plan/                  Implementation source of truth
.github/workflows/     Linux CI
artifacts/             Generated logs (ignored by Git)
```

Root files configure dependencies, containers and the shared workflow. Backend tests stay
beside the Django app they exercise. Build output, caches, local environment files and raw
logs are ignored. CI retains raw logs as downloadable workflow artifacts; checked-in
verification documents keep the commands, outcomes and selected screenshots.

## Hosted application

[Open Personal Notes](https://personal-notes-demo.onrender.com).
Create a fictional account, sign out/sign in, and open Settings to change its password
or confirm deletion. The workspace provides note creation, formatting, search and autosave. Folders, Trash and guest demo remain later increments.
Free hosting sleeps when idle, so the first visit can be slow. Source remains private;
the application URL is publicly reachable.

## Try it locally

Prerequisite: Docker Desktop (or Docker Engine with Compose v2) running. From a fresh clone:

```sh
docker compose up --build --wait
```

Open [the workspace](http://localhost:8000/workspace/notes) or [health](http://localhost:8000/api/health/). The default port binds only to loopback. `APP_PORT=8080 docker compose up --build --wait` selects another port. Safe disposable defaults are included; `.env.example` documents optional overrides. Do not reuse these settings for hosting.

Startup migrates Postgres before Gunicorn starts. A named `notes-db` volume holds data. `docker compose down` stops the app and retains the volume. `docker compose down --volumes` **deletes the local database**. Startup also removes one bounded batch of expired accounts, sessions and throttle records.

## Checks and migrations

```sh
# Explicit migration command (also runs on startup)
docker compose exec app .venv/bin/python backend/manage.py migrate --noinput
# Backend tests against the running Postgres database
docker compose exec app .venv/bin/python backend/manage.py test core accounts notes --verbosity 2
# Lint/format and migration drift, using the dev-dependency image
docker build --target checks -t notes-checks .
docker run --rm notes-checks .venv/bin/ruff check .
docker run --rm notes-checks .venv/bin/ruff format --check .
docker compose exec app .venv/bin/python backend/manage.py makemigrations --check --dry-run
# TypeScript checks and production assets (Node 24 installed locally)
cd frontend
npm ci
npm run check
npm run build
```

Python 3.13 and uv users can run `uv sync --frozen`, then the same `uv run backend/manage.py …` commands, with the database variables from `.env.example` exported and `POSTGRES_HOST` pointing to a reachable Postgres 17. Compose does not expose Postgres to the host by default. The custom user model, including normalized username, guest flag and required expiry, is defined in the initial migration. Account and private note APIs use Django sessions and CSRF; guest creation remains a later increment.

For Vite development use Node 24, `npm ci` and `npm run dev` inside `frontend`. In a container on the Compose network `/api` proxies to `http://app:8000`; when running Vite on the host change that proxy target to `http://localhost:8000`. Vite serves source assets; the production image uses WhiteNoise and Gunicorn from one origin.

## Repeat the 1A exit check

With Docker running and host Python 3 available:

```sh
python3 scripts/exit_check.py
```

This builds without cache, starts an empty database in a unique disposable Compose project on port 18000, verifies migrations/health/shell/routes, writes a custom-user fixture with an unusable password, stops and recreates both services, verifies persistence, then removes only that check's volume. Set `EXIT_PORT` if 18000 is busy. The ordinary local project and volume are untouched.

Linux CI runs backend tests against Postgres 17, migration drift, Ruff, TypeScript, production build, npm audit and full-history Gitleaks. PR permissions are read-only; database credentials are disposable. Dependency lockfiles are committed. The clean exit check also exercises two disposable registered accounts and deletes them through the account API.

See [1A evidence and screenshots](docs/verification/1a/README.md), [implementation plan](plan/plan.md) and [workflow guidance](guidance.md). Each increment uses an issue, feature branch and reviewed PR; independent review remains necessary before merge.

## Production runtime and 1B verification

Normal Compose usage is unchanged. To verify the production runtime locally, install
host Python 3 and OpenSSL, keep Docker running, then use:

```sh
python3 scripts/runtime_check.py
```

This creates only disposable local containers, a temporary certificate authority and
random test credentials. It checks production startup, verified Postgres TLS, rejected
certificate/hostname mismatches, safe startup failures and security headers, then
cleans up its containers, network, image and temporary secrets. It does not connect to a provider. The separate hosted verification uses the real
Render/Neon environment.

See [runtime/deployment runbook](docs/deployment/runtime.md) and
[1B verification evidence](docs/verification/1b/README.md). Production
settings are documented in `.env.production.example`; real values belong only in the
provider's runtime secret configuration. See [1C account/session evidence](docs/verification/1c/README.md) for current results and limits.

## Account behaviour

Open http://localhost:8000 to create a fictional account or sign in. Usernames are case-insensitive; passwords use 15–128 characters. Settings support password change (signs out every session) and confirmed account deletion. Accounts expire 30 days after registration or last successful sign-in; sessions have a fixed 12-hour maximum. There is no password recovery. Startup and admission clean expired records in bounded batches; the same routine is available with `docker compose exec app .venv/bin/python backend/manage.py cleanup_expired`. Ordinary use does not renew either deadline.

## Private notes API (2A)

The API supports owned note creation, retrieval, title/body search and conditional edits. The browser workspace still has labelled placeholders; a working editor/autosave is increment 2B. Run the repeatable API journey on an isolated clean stack with:

```sh
python3 scripts/exit_check.py --notes
```

Or start normal Compose and run `python3 scripts/notes_check.py http://localhost:8000`. That script creates two fictional accounts, exercises ownership/content/save-conflict checks and deletes its accounts and notes afterward. It consumes the normal signup allowance; it never resets production throttles. See [2A evidence and API contract](docs/verification/2a/README.md).


## Writing and recovery (2B)

Use All notes → New note, enter a title and format text with the toolbar. Changes save after about 800 ms. Save failures retain the draft with Retry. Conflicts offer Copy my text or confirmed Reload saved version. Internal navigation and sign-out flush pending edits; closing a dirty tab prompts where supported. Drafts remain in memory and can be lost in a browser crash.

Repeat the isolated Chromium journey with Docker:

```sh
python3 scripts/writing_check.py
```

It creates a fresh disposable Compose database, exercises real signup/writing/reload/two-tab conflicts at quota/failure recovery/narrow layout/session-loss copying, deletes its account, and removes only its temporary stack. Screenshots/logs go under ignored `artifacts/2b/`. See [2B evidence](docs/verification/2b/README.md), including the scoped development dependency advisory review.
