# 1B verification — local preparation only

[Issue #5](https://github.com/ver1812/personal-notes-demo/issues/5) ·
Branch: `codex/5-production-runtime` · Base: merged 1A PR #4 / `9d59d7a`.

**1B is not complete.** The owner has now authorised deployment to finish 1B.
Provider account access is pending. No provider account/resources/secrets/payment
settings were changed and no actual HTTPS origin exists yet. The plan's 1B checkboxes
remain open. Authentication remains outside this increment.

## Executed local evidence — 15 November 2026

| Command/check | Observed result |
| --- | --- |
| `uv run backend/manage.py test core --verbosity 2` against local Postgres 17 | 14 tests passed, including production configuration, proxy trust, headers, sanitised logs and startup failure handling |
| `ruff check .` and `ruff format --check .` | Passed |
| Representative production `manage.py check --deploy --fail-level WARNING` | Passed with no issues; uses disposable settings, no provider credentials |
| `python3 scripts/runtime_check.py` | Passed: real TLS Postgres connection with certificate/hostname verification and channel binding, production migrations/startup, health, response headers, untrusted CA and wrong hostname rejection, missing-setting rejection, redacted failures |
| `python3 scripts/exit_check.py` | Passed: clean build, empty-database migration, health, SPA links/assets, correct missing routes, fixture persistence after Compose recreation |

The runtime preflight generates random disposable settings and a one-day private CA,
uses isolated local containers/network, and removes its containers, anonymous database
volume, network, image and temporary secrets afterward. It asserts TLS use using
`pg_stat_ssl` on the actual database connection. Proxy HTTPS is simulated by a request
from a configured trusted local peer; public HTTPS and the provider boundary are not
verified by that simulation. The new tests do not introduce sessions or accounts.

Raw logs live under ignored `artifacts/1b/` locally. Linux CI repeats backend/frontend,
secret scan, Compose checks and the production-runtime preflight; integration logs are
uploaded as workflow artifacts. PR checks identify the final verified commit.

## Try it locally

For the existing workspace shell:

```sh
docker compose up --build --wait
```

Open <http://localhost:8000/workspace/notes>. Normal Compose still uses local mode,
loopback publishing and its existing named Postgres volume.

For production preparation, with Docker, host Python 3 and OpenSSL installed:

```sh
mkdir -p artifacts/1b
python3 scripts/runtime_check.py > artifacts/1b/runtime-check.log 2>&1
```

This creates no remote resources. It runs Django production checks, uses one Gunicorn
worker/two threads and exercises verified database TLS locally. It does not expose a
finished demo or provide a real hosted URL.

## Hosted exit check — not run

The actual HTTPS health URL, edge forwarding policy, SPA reload/API 404 at the real
origin, database survival across redeploy, free-service cold start, provider-managed
logs and account-specific zero-spend settings all remain unverified. Public free-tier
documentation was reviewed, but must be rechecked at provisioning time.

See the [deployment/runtime runbook](../../deployment/runtime.md) for sources,
configuration requirements, sanitised startup events and the remaining hosted checks.
Do not mark 1B complete, close #5 or enable authentication based on local results.
