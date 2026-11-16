# 1C — registered accounts and sessions

Issue: [#7](https://github.com/ver1812/personal-notes-demo/issues/7).
Branch: `codex/7-registered-sessions`, from merged 1B `084216a`.

Implementation, local verification and the hosted functional checks passed. The
[independent authentication review](review.md) found two P2 input-boundary errors; both
are fixed and independently verified. Post-fix HTTPS verification passed. **1C is complete.**
[PR #8](https://github.com/ver1812/personal-notes-demo/pull/8) records the current review state.

## Local evidence — 16 November 2026

- 36 backend tests pass against PostgreSQL 17, including real Argon2, username/password
  rules, anonymous/authenticated CSRF failures, session rotation, fixed session deadline,
  account expiry before cleanup, two-session password invalidation and confirmed deletion.
- Transaction tests run simultaneous signups at a one-account limit: one 201 and one 409.
  Cleanup skips a locked account and rechecks its expiry after renewal.
- Cleanup runs in bounded batches of 100 and prunes expired accounts, sessions, cache
  throttle records and Axes attempts. Repeating it is safe. Cascading workspace relations
  will be added with their models in later increments.
- Ruff and migration drift checks; TypeScript/build and npm audit pass. A pinned
  `pip-audit==2.10.1` audit of the runtime environment found no known vulnerabilities.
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
  hasher. Production retains one Gunicorn worker/two threads after hosted measurement.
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
  The hosted X-Forwarded-For lockout probe passed; a forged CF-Connecting-IP was
  rejected upstream by Cloudflare (403 / error 1000), so no application-trust claim
  is inferred from that blocked request.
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

## Hosted functional checks — 16 November 2026

- Source `0a8d408f252dd54854cc352c02b8c57fa69a8fac`, Render deployment
  `dep-dbtdh9jm8hqs73ajoo80`, live at 10:20:09 UTC. [Source CI passed](https://github.com/ver1812/personal-notes-demo/actions/runs/43847512016),
  including backend, frontend, both integrations, Gitleaks and SonarCloud.
- Real HTTPS signup → sign-out → sign-in passed with two generated fictional accounts;
  the browser repeated this journey with a third fictional account, including uppercase
  username sign-in and Enter-key submission. Settings deep-link reload passed.
- Actual session cookie: Secure, HttpOnly, SameSite=Lax, expiry no later than 12 hours.
  CSRF cookie Secure. Login rotated the CSRF cookie. API responses no-store.
- Missing/bad CSRF and hostile Origin were rejected on anonymous mutations. Missing
  CSRF was also rejected for authenticated password change and account deletion.
- Password change invalidated both existing sessions, including the current one. The
  new password signed in successfully. Another account's session remained valid.
  Deletion required explicit confirmation and the current password.
- Both distinct-account concurrent sign-ins in the first lifecycle probe succeeded.
  Its latency values were lost when a later diagnostic assertion failed, so no numeric
  times are claimed for that pair. A follow-up timed two simultaneous legitimate sign-ins
  to the existing browser fixture: **4.394 and 3.135 seconds**. Same-user renewal is
  deliberately serialized by the user-row lock. These are warm request measurements,
  not a load test or a claim about sustained throughput.
- Render one-minute memory samples over 10:20–10:25 UTC reached **95,453,180 bytes**
  (about 91 MiB) against **536,870,900 bytes** (512 MiB). Sampling can miss short peaks;
  no worker failure/OOM appeared in the inspected logs. One worker/two threads and
  Django's default Argon2 parameters remain unchanged.
- Four failed login responses were 401; fifth and sixth were 429 with retry information,
  despite a different forged X-Forwarded-For value each time. Cloudflare rejected a forged
  CF-Connecting-IP with 403 / error 1000. The original check incorrectly expected that
  provider-rejected request to reach Django; the script now varies only the supported XFF
  diagnostic. The lifecycle assertions before it passed and both generated accounts were
  deleted by the script's finally block. This was a probe assumption fix, not weakened
  authentication or certificate validation. Separate follow-up lockout/cookie checks passed.
- Signup throttling returned 429 with Retry-After after the normal three attempts/hour/IP.
  It was left enabled; no quota resets or bypasses were used to repeat hosted tests.
- All three hosted test accounts were deleted through their own password-protected APIs.
  The earlier 1B inactive fixture is subject to the newly implemented expiry cleanup.
- Provider application-log samples contain fixed sanitised events for Django/CSRF/Axes;
  no request bodies, cookie values or query strings appeared in the sample. This does not
  establish all provider-internal logging or retention.
- Render remains Free, auto-deploy off; Neon remains the existing Free database. Runtime
  secrets remain solely in the provider. Repository visibility remains private.

The scripted lifecycle's first failed run is retained as ignored diagnostic evidence;
its status is not presented as a wholly green run. The individual hosted assertions,
follow-up probes and browser journey collectively verify the required functional checks.
The corrected full script also runs against a fresh disposable local database in CI.

![Hosted account settings, desktop](hosted-settings-desktop.jpg)

[Mobile signup](hosted-signup-mobile.jpg) and [mobile settings](hosted-settings-mobile.jpg)
were checked at 390×844; desktop at 1440×900. No horizontal overflow, browser console
warnings/errors or CSP errors were observed.

## Review handoff

The [independent authentication review](review.md) is complete through `3f87bcf`, with
no outstanding material findings. Both input-validation fixes have regression coverage.
Final application source: `3f87bcf07dd06abc48da36f6c1cb1ec8497ace01`.
Render deployment `dep-dbtdr3utlv9c73f2r0og` became live at **10:41:13 UTC**.
[Reviewed source CI passed](https://github.com/ver1812/personal-notes-demo/actions/runs/43850619469),
including all 36 backend tests and both integrations. On this exact deployment, real
HTTPS probes returned JSON 400 for the bounded deeply nested payload and generic JSON
401 for lone high/low surrogate passwords. Health, SPA/assets, API/admin/missing-asset
errors, security/forwarding headers and HTTP-to-HTTPS checks passed again.

The original lifecycle/cookie/concurrency checks above apply to unchanged account
behaviour; the review fixes only reject additional malformed inputs. Review and
functional exit checks are complete. Later note/editor/guest increments are untouched.
