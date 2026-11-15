# 1B — hosted foundation verification

[Issue #5](https://github.com/ver1812/personal-notes-demo/issues/5) ·
[PR #6](https://github.com/ver1812/personal-notes-demo/pull/6) ·
Branch: `codex/5-production-runtime` · Base: merged 1A PR #4 / `9d59d7a`.

**1B implementation and hosted exit check passed.** The owner authorised deployment to complete
1B. Authentication, account endpoints and note editing remain outside this increment.

## Hosted configuration — 15 November 2026

| Setting | Observed configuration |
| --- | --- |
| Shell | <https://personal-notes-demo.onrender.com/workspace/notes> |
| Health | <https://personal-notes-demo.onrender.com/api/health/> |
| Render service | `srv-dbt2jegae00c739fu7u0`, Free web service, Frankfurt |
| Render billing safeguard | Owner confirmed no payment method saved; never upgraded or added a card |
| Deployment policy | Manual only (`autoDeploy=no`); private GitHub repository; visibility unchanged |
| Web runtime | Repository Dockerfile, non-root runtime, one Gunicorn worker / two threads, no persistent disk |
| Render readiness | Default TCP readiness; startup refuses to listen until configuration/checks/migrations pass; API health verified separately over HTTPS |
| Database | Neon Free organisation `org-ancient-river-44180617`, project `sweet-glitter-08065128`, branch `br-rough-boat-b97knx7v` |
| Database sizing | PostgreSQL 17, AWS Frankfurt, fixed 0.25 CU, plan-default scale-to-zero |
| Secrets | Provider environment only; no secret values in Git, images or PR CI |
| Proxy policy | Explicit Render Free HTTPS-edge mode; caller forwarding headers discarded |

Neon compute `ep-plain-unit-b9iyafej` was observed in `idle` state, with automatic
suspension recorded at 22:14:02 UTC, before the wake-up test. No manual suspension or
restart was used.

The Free plans were checked against current [Render terms](https://render.com/docs/free)
and [Neon pricing](https://neon.com/pricing). Neon API reports the organisation's plan
as `free`; Render API reports the service compute plan as `free`. Render payment-method
state is an owner attestation because the MCP interface does not expose billing cards.
No paid resources or billing changes were made.

## Executed checks

| Check | Result |
| --- | --- |
| Backend / settings / proxy / log tests | 17 passed against Postgres; migration drift and Ruff pass |
| Frontend | TypeScript, production build and npm audit pass |
| Local Compose exit check | Clean build, empty-DB migration, routes/assets and persistence pass |
| Local production preflight | Deployment checks, TLS startup, untrusted CA/hostname rejection and redacted failure checks pass |
| Actual Neon connection | PostgreSQL major 17; client-side libpq `ssl_in_use=true` with `verify-full`, trusted OS CA bundle and channel binding required |
| Public HTTPS | Valid certificate, health JSON 200, shell deep-link reload, compiled JS/CSS, API JSON 404, missing asset 404, admin 404 |
| Headers / forwarding | CSP, HSTS, nosniff, frame denial, no-referrer and API no-store present; hostile forwarding headers cannot alter host/scheme; HTTP redirects to HTTPS |
| Redeploy persistence | Inactive fixture `deployment_fixture_1b`, ID 1, retained its original creation/expiry values after replacing the first application instance |
| Real idle / cold start | Render worker shutdown at 22:23:58 UTC; first HTTPS health request at 22:25:50 UTC returned healthy JSON 200 after 24.130 seconds; unchanged fixture verified afterward |

The fixture has an unusable password, is inactive and expires at 21:56:39 UTC on 16 November 2026.
It is kept for reviewer evidence; it is not a usable registered account. Physical
expiry cleanup is implemented in 1C. No public endpoint can create or access it.

Neon terminates the client TLS connection at its proxy. Client-side libpq state was
checked directly; a database backend's internal `pg_stat_ssl` row is not evidence of
the application-to-Neon TLS boundary. The image's OS CA bundle is resolved explicitly
because the binary driver's OpenSSL default store differs from the base image.
Certificate or hostname verification was never disabled.

## Logs and evidence

Raw local outputs are ignored under `artifacts/1b/`. Linux CI uploads logs as workflow
artifacts. Deployed source: `ae96c53e2ed0a89866aa35ba6556dc779f38c75b`.
Final deploy `dep-dbt2qed6e07s73b93u7g` became live at 22:08:29 UTC.
[Linux CI for this source passed](https://github.com/ver1812/personal-notes-demo/actions/runs/43767273774),
including the quality gate in PR #6. The application build is pinned; subsequent
changes in this PR record evidence only, and auto-deploy remains off.
The hosted service received no agent HTTP requests between 22:09:12 and 22:25:50 UTC.
Render's old instance `hqrhg` emitted shutdown events at 22:23:58 UTC. The first
wake-up request took 24.130 seconds and returned application JSON 200; the complete
probe ran from 22:25:50.319 to 22:26:14.466 UTC. A new instance `5l54v` completed
startup migrations at 22:26:08.529 UTC. Neon resumed at 22:26:07 UTC. The fixture's ID,
creation time, expiry, inactive flag and unusable-password flag were unchanged after
both redeployment and cold start. No synthetic restart was substituted for idling.

Observed provider app logs contain fixed startup phases and sanitised Django/Gunicorn
events. A non-sensitive query marker did not appear, and neither runtime secret nor
database URL appeared in the inspected sample. A separate request-log query returned
no entries. This is an observation of the available sample, not a claim about all
internal provider logging or retention.

The scanner's HTTP-protocol finding is scoped out only on the intentional HTTP-to-HTTPS
negative test (`NOSONAR(S5332)`). Every HTTPS probe requires CA and hostname validation.
All other checks remain enabled.

## Try or repeat

Open the hosted shell link above, or run locally:

```sh
docker compose up --build --wait
```

Then open <http://localhost:8000/workspace/notes>. Normal Compose keeps its local
named Postgres volume and does not use the hosted credentials.

With host Python 3, OpenSSL and Docker:

```sh
python3 scripts/runtime_check.py
python3 scripts/hosted_check.py https://personal-notes-demo.onrender.com
```

The first command creates and removes disposable local TLS/database resources. The
second reads the real hosted origin, validates certificates and tests routes/headers;
it does not itself prove redeploy persistence or a prior idle state. Avoid running it
during a cold-start idle window because HTTP requests keep the service awake.

See the [runtime runbook](../../deployment/runtime.md) for repeat deployment and safe
startup diagnostics. 1C must implement the planned session/account controls and verified
client-address handling before relying on per-IP throttles; no such auth claims are
made here.

## Review handoff

The hosted checks and all source CI checks passed. PR #6 is ready for independent
review before merge; the source branch is intentionally retained and automatic
hosting deploys stay off. Issue #5 closes when that reviewed PR is merged. No 1C
account, session or authentication work was started.
