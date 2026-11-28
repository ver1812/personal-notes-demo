# Personal Notes Demo

A security-focused notes app for a portfolio walkthrough, rebuilt in November 2026 from an earlier hobby project. Write formatted notes, search titles and body text, organise notes in folders, mark favourites, download individual notes as text, and restore notes from Trash. A temporary demo workspace opens without registration. A fictional account lets you return later.

[Open the demo](https://personal-notes-demo.onrender.com) · [v0.2.0 walkthrough and deployment](docs/deployment/v0.2.0.md) · [Security assessment](docs/verification/4a/README.md) · [Threat model](docs/verification/4a/threat-model.md)

Select **Try demo**, create and format a note, file it with **Move note**, reload, then search for a word from the note body. Trash and restore the note, then select **End demo** to delete the temporary workspace. Use fictional data only. The free Render service sleeps when idle, so the first visit can take about a minute.

![Desktop editor showing a fictional note](docs/verification/3c/desktop.png)

[Mobile search capture](docs/verification/3c/mobile.png) · [More sample-data captures](docs/verification/3c/README.md#sample-data-captures)

## Run locally

With Docker Engine or Docker Desktop and Compose v2 running, start a fresh checkout with:

```sh
docker compose up --build --wait
```

Open [localhost:8000](http://localhost:8000). Compose supplies disposable local settings, binds to loopback and runs migrations before starting the app. Set `APP_PORT=8080` if port 8000 is occupied. `docker compose down` stops the stack and leaves the database volume intact.

## Stack and checks

Python 3.13 and Django 5.2 serve the session-backed JSON API and built SPA through Gunicorn and WhiteNoise. The UI uses React 19, TypeScript, Vite, React Router, TanStack Query and Tiptap. PostgreSQL 17 stores the workspace. The hosted demo uses a single Render Free web service and Neon Free PostgreSQL.

Run the isolated integration checks with Docker and host Python 3:

```sh
python3 scripts/exit_check.py
python3 scripts/exit_check.py --notes
python3 scripts/writing_check.py
python3 scripts/runtime_check.py
```

The runtime check also needs OpenSSL. These commands use disposable projects and clean up their own data. For the Django suite after starting Compose:

```sh
docker compose exec app .venv/bin/python backend/manage.py test core accounts notes
```

For editor, writing and build checks with Node 24:

```sh
cd frontend
npm ci
npm run check
npm run test:editor
npm run test:writing
npm run build
```

See the [CI workflow](.github/workflows/ci.yml), [API reference](docs/api.md), [deployment runbook](docs/deployment/runtime.md), and [project status](Status.md).

## Security and limits

The server scopes note and folder queries to the signed-in account. For edits, it compares the submitted revision with the current revision under a database lock. A stale save keeps the draft in the editor for copying or recovery. [Ownership and conflict checks](docs/verification/2a/README.md) · [Writing checks](docs/verification/2b/README.md)

Guest workspaces expire after 24 hours, registered sessions after 12 hours, and registered workspaces after 30 days without a successful sign-in. There is no password recovery. Authorized database operators can read stored notes. Unsaved drafts are held in memory. Some clients can receive weak ETags from the hosting proxy and be unable to save existing notes. Free-tier quotas and service sleep can interrupt the demo. See the [threat model](docs/verification/4a/threat-model.md) and [remaining project scope](plan/plan.md).
