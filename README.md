# Personal Notes Demo

A security-focused Python/full-stack portfolio project. Increment 1A provides a local Django/Postgres application and responsive React workspace preview. The 1B skeleton is hosted for infrastructure verification; account and note features remain future work. The shell has labelled placeholders; accounts, authentication, note storage and deployment are future increments. Use fictional sample data only.

## Repository layout

```text
backend/
  manage.py            Django command entry point
  src/
    accounts/          Custom user and migrations
    config/            Django settings, URLs and WSGI
    core/              Health endpoint and backend tests
frontend/
  src/                 React components and styles
scripts/               Local verification and screenshot tools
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

## Hosted skeleton

[Open the hosted shell preview](https://personal-notes-demo.onrender.com/workspace/notes).
This is the same labelled workspace shell, not a finished notes application. It cannot
sign you in or save notes yet. Free hosting sleeps when idle, so the first visit can
be slow. Source remains private; the shell URL is publicly reachable.

## Try it locally

Prerequisite: Docker Desktop (or Docker Engine with Compose v2) running. From a fresh clone:

```sh
docker compose up --build --wait
```

Open [the workspace](http://localhost:8000/workspace/notes) or [health](http://localhost:8000/api/health/). The default port binds only to loopback. `APP_PORT=8080 docker compose up --build --wait` selects another port. Safe disposable defaults are included; `.env.example` documents optional overrides. Do not reuse these settings for hosting.

Startup migrates Postgres before Gunicorn starts. A named `notes-db` volume holds data. `docker compose down` stops the app and retains the volume. `docker compose down --volumes` **deletes the local database**. The hosted service is a shell preview; no authentication flow exists yet.

## Checks and migrations

```sh
# Explicit migration command (also runs on startup)
docker compose exec app .venv/bin/python backend/manage.py migrate --noinput
# Backend tests against the running Postgres database
docker compose exec app .venv/bin/python backend/manage.py test core --verbosity 2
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

Python 3.13 and uv users can run `uv sync --frozen`, then the same `uv run backend/manage.py …` commands, with the database variables from `.env.example` exported and `POSTGRES_HOST` pointing to a reachable Postgres 17. Compose does not expose Postgres to the host by default. The custom user model, including normalized username, guest flag and required expiry, is defined in the initial migration. No account API is exposed.

For Vite development use Node 24, `npm ci` and `npm run dev` inside `frontend`. In a container on the Compose network `/api` proxies to `http://app:8000`; when running Vite on the host change that proxy target to `http://localhost:8000`. Vite serves source assets; the production image uses WhiteNoise and Gunicorn from one origin.

## Repeat the 1A exit check

With Docker running and host Python 3 available:

```sh
python3 scripts/exit_check.py
```

This builds without cache, starts an empty database in a unique disposable Compose project on port 18000, verifies migrations/health/shell/routes, writes a custom-user fixture with an unusable password, stops and recreates both services, verifies persistence, then removes only that check's volume. Set `EXIT_PORT` if 18000 is busy. The ordinary local project and volume are untouched.

Linux CI runs backend tests against Postgres 17, migration drift, Ruff, TypeScript, production build, npm audit and full-history Gitleaks. PR permissions are read-only; database credentials are disposable. Dependency lockfiles are committed. Future account/expiry/security controls are not claimed by this increment.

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
provider's runtime secret configuration. Account features remain out of scope until increment 1C.
