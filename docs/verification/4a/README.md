# 4A security assessment

On 28 November 2026, application candidate `9c33b20940446bb3cddacf55143bb230a066a7a4` passed the security checks and a separate GPT-6.2 Astra review. The issue found in stale account Settings was fixed and covered by regression tests. Deployment of the reviewed application is part of 4B. [Issue #19](https://github.com/ver1812/personal-notes-demo/issues/19) · [PR #20](https://github.com/ver1812/personal-notes-demo/pull/20) · [Threat model](threat-model.md) · [Independent review](review.md)

| Check | Result |
| --- | --- |
| PostgreSQL 17 and backend | 70 Django tests and three transport tests passed. Ruff, migration drift and migration application passed. The separate Compose API exit check exercised private note isolation, conditional saves and persistence. |
| Frontend and browser | Frontend lint, types, editor tests, 21 writing tests and the production build passed. All 11 Chromium journeys passed, including stale Settings. |
| Dependency and secret scanning | `pip-audit` 2.10.0 reported zero known advisories from the hashed, locked Python export. Both production and full npm audit reported zero advisories at check time. Redacted Gitleaks v8.30.0 reported no leaks in the Git history it scanned. |
| Representative production runtime | Django deployment checks and the HTTPS proxy checks passed. PostgreSQL TLS verified the trusted endpoint and rejected an untrusted CA and hostname mismatch. Startup failed closed without required configuration. The production process log check found the generic request event and confirmed that the fictional query value and disposable secrets were absent. |

The candidate passed all five jobs in [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/46183208923) and [PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/46183303458). The Python audit used `uv export --locked --no-emit-project --no-header --no-annotate --quiet -o requirements.txt` and `uvx --from pip-audit==2.10.0 pip-audit --disable-pip --require-hashes -r requirements.txt` in a disposable container.

## Hosted baseline

The existing Render service served 3C commit `b6a9040eec92746ed087e033026b442eb3d36021`. The HTTPS check verified the 3C assets, certificate, redirect, host and proxy handling, security headers, SPA reloads and missing-route boundaries. A disposable registered account confirmed host-only Secure cookies with `Path=/` and `SameSite=Lax`, an HttpOnly session cookie with a lifetime within 12 hours, and an unauthenticated session after account deletion. The owner supplied sanitized excerpts showing completed migrations, generic HTTP worker events and suppressed Django request details. [Hosted check](../../../scripts/hosted_check.py) · [Demo](https://personal-notes-demo.onrender.com)

The sampled logs cover application behavior and selected provider output. The [threat model](threat-model.md) records the remaining limits, including in-memory drafts, proxy-weakened ETags and operator access to stored notes. The separate AI-assisted code review supports this portfolio assessment. A professional audit is outside its scope.
