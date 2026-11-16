# 1C — registered accounts and sessions

Issue: [#7](https://github.com/ver1812/personal-notes-demo/issues/7).
Branch: `codex/7-registered-sessions`, from merged 1B `084216a`.

Implementation and local checks are complete. Hosted exit checks and independent
review remain pending; unchecked plan items are not completion claims.

## Local evidence — 16 November 2026

- 34 backend tests pass against PostgreSQL 17, including real Argon2, username/password
  rules, anonymous/authenticated CSRF failures, session rotation, fixed session deadline,
  account expiry before cleanup, two-session password invalidation and confirmed deletion.
- Transaction tests run simultaneous signups at a one-account limit: one 201 and one 409.
  Cleanup skips a locked account and rechecks its expiry after renewal.
- Cleanup runs in bounded batches of 100 and prunes expired accounts, sessions, cache
  throttle records and Axes attempts. Repeating it is safe. Cascading workspace relations
  will be added with their models in later increments.
- Ruff and migration drift checks; TypeScript/build and npm audit pass.
- Clean Compose exit check passes: empty-DB migrations, routes/assets, full generated
  two-account journey, logout/login, password invalidation, deletion and persistence fixture
  after service replacement. Local parallel sign-ins took 0.065 and 0.063 seconds.
- Production preflight passes: Django deployment checks, verified-TLS startup and rejection
  of wrong CA/hostname or missing production settings. This is local evidence only.
- Browser registration → settings → sign-out → uppercase-username sign-in passed in the
  in-app browser. Settings show account/session deadlines and the deletion confirmation.

![Local settings with fictional account](local-settings.jpg)

Raw logs are ignored and CI uploads downloadable artifacts. Generated check credentials
and session cookies are never printed or committed. `scripts/account_check.py` creates
exactly two disposable fictional accounts and deletes those accounts through their own
password-protected API after the check. Do not repeatedly run it against the hosted origin:
it consumes the normal three-signups/hour/IP limit.

## Decisions and limits

- Django database sessions, no browser persistent token storage. CSRF explicitly covers
  every implemented mutation, including anonymous signup/login/logout. Login rotates the
  session and CSRF secret. Client refreshes CSRF after login and lazily before mutations.
- Argon2 uses Django's default cost (100 MiB per hash), with no reduced-cost production
  hasher. Production remains one Gunicorn worker/two threads pending hosted measurement.
- Registered admission locks the seeded pool row before counting/inserting. Account
  renewal, password change, deletion and cleanup coordinate through user row locks.
  Expired accounts cannot sign in to renew themselves. Ordinary use does not renew account
  expiry or the fixed 12-hour session. Password change signs out the current session;
  every old session fails Django's password-derived auth-hash check on its next request.
- Axes stores username/IP counters for five failed attempts per pair, with 15-minute
  cooldown. Successful login resets that pair. Arbitrary user-agent, accept, query and
  credential payload fields are excluded from its attempt records. Success/failure
  history logging is disabled. Expired counters are pruned by cleanup and Axes itself.
- Signup (three/hour/IP) and current-password checks (five/15 minutes/IP) use Django's
  shared database cache. These are coarse best-effort throttles; cache increment is not
  an atomic quota guarantee, and fixed windows allow bursts near a boundary. Account
  capacity is enforced separately by the transactional pool lock. No DDoS claim is made.
- The public Render Free edge overwrites `CF-Connecting-IP`, as documented in
  [Render's proxy guidance](https://render.com/articles/host-pocketbase-on-render).
  Only this single valid address is accepted in Render mode. Missing/malformed values
  share a restrictive fallback bucket. Caller `X-Forwarded-For` is never used. Local
  development uses the socket peer; generic production CIDR mode conservatively shares
  a proxy bucket and needs a separately verified client-address policy for another host.
  Actual hosted forged-header lockout verification remains pending.
- Forms and navigation memory reset at account transitions; cross-tab changes trigger
  a session refresh, and focus/periodic checks catch expiry. Older session-read responses
  cannot overwrite a newer login/logout. No query/editor cache exists in this increment;
  later notes work must retain this reset contract. No notes or guest APIs are exposed.

## Repeat locally

```sh
docker compose up --build --wait
docker compose exec app .venv/bin/python backend/manage.py test core accounts --verbosity 2
python3 scripts/exit_check.py
python3 scripts/runtime_check.py
```

Open http://localhost:8000, create a fictional account, sign out/sign in, then open
Settings to change its password or confirm deletion. `cleanup_expired` is also available
as a management command and runs after migrations at startup and before account admission.

## Hosted exit check — pending

Deploy only after source CI passes. Repeat signup → sign-out → sign-in on the real HTTPS
origin, verify secure cookie flags and anonymous/authenticated CSRF rejection, measure
both concurrent legitimate sign-ins and Free-instance memory, and verify that spoofed
client-address headers cannot bypass lockout. Record deployed SHA and actual observations
here. Keep the service Free, automatic deploys off and secrets in Render only.
