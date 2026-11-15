# Increment 1A verification

[Issue #3](https://github.com/ver1812/personal-notes-demo/issues/3) · [Implementation PR #4](https://github.com/ver1812/personal-notes-demo/pull/4)

This increment implements the local Django/Postgres/React skeleton. Deployment,
account endpoints and authentication remain outside its scope.

## Reproduce the checks

From the repository root, with Docker running:

```sh
mkdir -p artifacts/1a
docker compose up --build --wait
docker compose exec -T app .venv/bin/python backend/manage.py test core --verbosity 2
docker compose exec -T app .venv/bin/python backend/manage.py makemigrations --check --dry-run
docker build --target checks -t notes-checks .
docker run --rm notes-checks .venv/bin/ruff check .
docker run --rm notes-checks .venv/bin/ruff format --check .
python3 scripts/exit_check.py > artifacts/1a/exit-check.log 2>&1
```

With Node 24, run `npm ci`, `npm run check`, `npm run build` and
`npm audit --audit-level=high` inside `frontend/`.

The exit check builds without cache, migrates an empty database and verifies JSON health,
recognised SPA deep links, built JS/CSS, JSON API 404s and missing-asset 404s. It writes
an internal custom-user fixture with an unusable password, recreates both Compose
services and retrieves the same record. Its unique disposable project and volume are
removed afterward; the normal local database is untouched.

## Recorded results

The initial 1A checks passed on 15 November 2026. After the repository reorganisation,
the backend suite, migration drift, lint/format, TypeScript/build/audit, secret scan and
full Compose exit check are rerun before merge. Final outcomes and the exact checked
commit are recorded in PR #4 and its Actions checks.

Raw logs are generated output, stored locally under ignored `artifacts/` and uploaded
by Linux CI as downloadable workflow artifacts with a 14-day retention period. Git
keeps this reproducible summary and selected screenshots. Earlier raw logs remain
available in the pre-cleanup Git history.

## Shell captures

Chrome captures at 1440×900 desktop and 390×844 mobile were checked for a rendered
shell, disabled feature placeholders and no horizontal overflow. The reorganisation
does not change the frontend design.

![Desktop workspace shell at 1440×900](desktop.png)

![Mobile workspace shell at 390×844](mobile.png)

To recapture, run the normal app on port 8000. Start an isolated headless Chrome with
`--remote-debugging-port=9223 --remote-allow-origins='*' --user-data-dir=/tmp/notes-shell-capture`,
then run `node scripts/capture_shell.mjs` with Node 24. A Node container may use
`CDP_HOST=host.docker.internal`. Close the temporary browser afterward.

Next increment 1B can rely on the multi-stage image, initial custom-user migration,
health endpoint and explicit SPA/API/asset routing. It must implement its own hosting,
proxy and TLS configuration. Account/session behavior belongs to 1C.
