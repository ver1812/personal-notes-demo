# 1B runtime and deployment runbook

**Status: 1B hosted exit check passed.** Authentication remains
out of scope. Resource identities and executed observations are recorded in
[1B verification](../verification/1b/README.md). The owner authorised the deployment
and confirmed Render has no saved payment method. Neon reports a Free organisation;
Render reports a Free web service. No billing method was added or paid plan selected.

## Free-tier review — 15 November 2026

This is a documentation review, not verification of the owner's account or the terms
at provisioning time. Recheck these pages and actual dashboard settings before any
future provisioning:

- [Render Free](https://render.com/docs/free) documents free web services, 750 monthly
  instance-hours and suspension at that limit. Idle services sleep after 15 minutes;
  wake-up can take about a minute. Filesystem changes are ephemeral. Free Render
  Postgres expires after 30 days, so the intended durable database remains Neon.
- Render can charge bandwidth/build overages when a payment method is present.
  Without one, services/builds are suspended at their respective limits. Use an account
  with **no payment method**; a build spending limit alone does not cover bandwidth.
  If that cannot be verified, stop. Do not substitute paid resources.
- [Neon pricing](https://neon.com/pricing) currently advertises a $0 Free plan, no credit
  card requirement and no time limit, including 100 CU-hours and 1 GB per project.
  Keep the project on Free with no payment method or paid upgrade. Confirm the actual
  limits, hard-stop behaviour, region and PostgreSQL 17 selection before provisioning.

Render's no-card state is owner-confirmed, rather than exposed by MCP; Free compute plans were verified through provider APIs. External
traffic thresholds, quota exhaustion and sleeping services can interrupt a free demo.

## Runtime contract

The image defaults to `DJANGO_ENV=local` when no mode is set. Compose provides only
local disposable values. On Render (`RENDER` set), startup refuses local mode. Set all
production variables explicitly in provider runtime settings, never in Docker build
arguments, a committed environment file, a PR or GitHub Actions secrets:

| Variable | Requirement |
| --- | --- |
| `DJANGO_ENV` | `production` |
| `DJANGO_SECRET_KEY` | Fresh generated secret, at least 50 characters; never a local/build value |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated exact service/custom hostnames; no schemes or wildcards |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Explicit HTTPS origins for those same hosts, no path or wildcard |
| `DJANGO_PROXY_MODE` | `render` on the verified Render Free web service; otherwise `cidr` |
| `DJANGO_TRUSTED_PROXY_CIDRS` | Required in `cidr` mode only: verified peers, never catch-all ranges |
| `DATABASE_URL` | PostgreSQL 17 URI with `sslmode=verify-full&channel_binding=require` |
| `PORT` | Provider HTTP listening port; defaults to 8000 |

Database CA verification resolves the image OS CA bundle explicitly (also when the
URL says `sslrootcert=system`). The binary driver's bundled OpenSSL defaults may differ
from the OS store, so a missing system CA bundle fails startup. A deliberately provisioned
CA file can instead be supplied via `sslrootcert` for a private CA (used by the local
check). Certificate and hostname verification cannot be downgraded. Neon recommends
[verify-full TLS](https://neon.com/docs/connect/connect-securely); its public certificate
chain should validate with the image's system CA store. The actual application-to-Neon TLS connection was verified; see the hosted evidence. Database URLs, passwords and keys must never be
copied into verification records.

`backend/start.py` validates settings, runs Django deployment checks in production,
then migrations, and starts Gunicorn only if all succeeded. Gunicorn uses one worker,
two threads and the provider's `PORT`. Application data lives in Postgres; the web
container holds only built assets and disposable runtime files. No SQLite fallback or
web-service data volume is supported.

## HTTPS and proxy boundary

[Render documents managed TLS and HTTP-to-HTTPS redirection](https://render.com/docs/tls).
The app also redirects HTTP and enables HSTS, Secure session/CSRF cookie settings,
HttpOnly/SameSite=Lax session settings, nosniff, no-referrer, frame denial and a
restrictive CSP. The HSTS preload directive does not register a domain in a preload list.
No session or authentication endpoints are introduced by this increment.

Gunicorn forwarding trust is disabled. Generic `cidr` mode accepts protocol values
only from explicit trusted peers, preserving the local-production test policy.

For this **Render Free web service**, set `DJANGO_PROXY_MODE=render`. Render documents
that its edge redirects public HTTP to HTTPS, while Free services cannot receive
private-network traffic. The application therefore treats its edge-to-app hop as
HTTPS without trusting any caller-supplied forwarding header. It discards forwarded
protocol/host/address values in this mode, so spoofed headers cannot cause an HTTPS
redirect loop or influence host selection. This policy applies only to this verified
platform boundary; do not reuse it on another host or a service with private ingress.

The mode fails startup unless Render identifies itself as a web service with a valid
`*.onrender.com` platform hostname. Empty host/origin variables derive only from
that documented platform identity; explicit host lists must include that hostname.
[Django recommends a custom scheme policy when proxy headers cannot be trusted](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header).
[Render's edge/TLS guidance](https://render.com/tutorials/web-service-vs-static-site/web-services)
and [Free networking restrictions](https://render.com/docs/free) define this boundary.
Actual HTTP redirects and hostile forwarding-header requests are tested by the
hosted verification command.

The CSP permits same-origin scripts, styles, fonts and API calls; blocks inline
scripts/styles, embeds and images; and denies framing and foreign form submissions.
It matches the existing compiled shell and the planned semantic editor content.
When Tiptap is introduced, use `injectCSS: false` and ship its required styles in the
same-origin CSS bundle, rather than allowing injected inline style tags. This option
is documented in the [Tiptap editor configuration](https://tiptap.dev/docs/editor/getting-started/configure).
The actual editor journey must still be checked in 2A/2B; no editor feature exists yet. API responses use `no-store`.
Admin and browsable API routes remain absent.

## Repeat deployment procedure

1. Review the exact commit and finish the free-tier/proxy checks above. Select a single
   Render **Free** Docker web service and a Neon **Free** PostgreSQL 17 project in
   compatible regions. Do not add a card or enable a paid tier.
2. Configure runtime variables from `.env.production.example` using provider secrets.
   Keep automatic deploys disabled; choose the reviewed commit explicitly. Use the
   repository Dockerfile; no separate frontend host, disk, worker or build secrets.
3. Set the health path to `/api/health/` and confirm the external hostname, runtime
   port and proxy policy. Do not expose the skeleton as a finished demo or enable
   sign-up. Creating a service can deploy immediately; verify Free-tier billing controls
   before creating it.
4. Deploy the reviewed SHA manually, then execute the hosted checklist below. A local
   check or simulated forwarded-header request cannot replace it.

## Hosted 1B exit check — passed on 15 November 2026

After provisioning, run the read-only origin checks and save their output:

```sh
python3 scripts/hosted_check.py https://ACTUAL-SERVICE.onrender.com
```

The command validates HTTPS certificates and tests health, SPA assets, API/asset
404s, security headers, HTTP redirects and spoofed forwarding headers. It does not
replace the database, redeploy, billing or cold-start checks below.


- [x] Record reviewed SHA, actual HTTPS origin and non-sensitive provider configuration.
- [x] Verify HTTPS health, certificate validity and HTTP redirection at the real edge.
- [x] Reload a deep SPA link; verify API JSON 404 and missing-asset 404.
- [x] Verify CSP/security headers on HTML, assets and API errors; test spoofed forwarding
      headers at the real edge and confirm peer trust.
- [x] Verify actual Neon database TLS/certificate validation and PostgreSQL major 17.
- [x] Insert a disposable internal fixture; redeploy the same reviewed application and
      prove the record survives without web-service filesystem persistence.
- [x] Allow the free service to sleep; measure a real cold start and recheck the fixture.
- [x] Confirm startup logs are sanitised and inspect provider-managed logs separately.

## Locating safe startup errors

Use the provider's service logs/deploy events (or `docker compose logs app` locally).
The entrypoint emits only fixed phases: `startup configuration invalid`,
`startup deployment checks failed`, `startup migration failed`, or
`startup migrations completed`. Failed configuration/checks/migrations exit nonzero;
no worker is started. Raw subprocess error output is suppressed. Django/Gunicorn
formatters omit request text, query strings, credentials and exception values;
Gunicorn access logging is off. This sacrifices traceback detail deliberately.

To investigate, reproduce the phase against a disposable local database using the
same code/configuration shape and the checked-in tests. Do not turn on production
DEBUG or publish environment dumps, raw connection errors, browser traces or keys.
Provider-managed access/build logs are outside this formatter policy and have not
been inspected; record that verification during the actual hosted check.

## Account-enabled runtime (1C)

Startup now runs `cleanup_expired` after migrations and before listening. Registration uses the same bounded cleanup before locking the admission pool. Session/account expiry is checked before private actions, independently of cleanup. The public Render mode reads the single edge-overwritten `CF-Connecting-IP` for auth throttles; caller X-Forwarded-For is discarded. See [1C evidence](../verification/1c/README.md) for actual HTTPS cookie/CSRF/concurrency measurements, the provider-rejected forged-header probe and the completed independent review/fixes.

To repeat the account journey with two generated disposable fictional accounts, use `python3 scripts/account_check.py https://personal-notes-demo.onrender.com`. This consumes two of the normal three signups/hour/IP; let the limit expire rather than resetting it. The script deletes its own generated accounts through the authenticated API. It never prints passwords or cookies.
