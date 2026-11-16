# Independent 1C implementation review

Date: 16 November 2026. Reviewed source: `3f87bcf07dd06abc48da36f6c1cb1ec8497ace01`.
Review performed by a separate AI review agent, independently of the implementation
agent, after the owner explicitly authorised it. This is not a professional security audit.

Scope: the actual `main...codex/7-registered-sessions` diff and tests, the plan/contracts,
admission/cleanup concurrency, expiry, CSRF, session rotation/invalidation, proxy identity,
throttling, sensitive logging and frontend account-state transitions.

Two confirmed P2 defects were reproduced against the local app and corrected:

| Finding | Consequence | Correction and regression |
| --- | --- | --- |
| Deeply nested bounded JSON raised an uncaught `RecursionError` | A ~24 KB CSRF-valid request returned HTML 500 instead of JSON validation failure | Catch at JSON parsing boundary; 12,000 nested arrays now return JSON 400 without creating an account |
| Unpaired Unicode surrogates reached Argon2's UTF-8 encoder | JSON-escaped invalid password text returned HTML 500 | Reject non-UTF-8-encodable strings before signup/login/new-password/current-password hashing; high/low surrogate regressions preserve account/password and return JSON errors |

The reviewer inspected both fixes and independently ran their two regression tests
against a separate disposable PostgreSQL database: **2 passed**, database removed
afterward. Valid Unicode and spaces remain accepted without trimming/normalisation.
The implementation agent also reran the entire backend suite: **36 passed**.

Final review conclusion: **no outstanding material findings**. The reviewer made no
hosted mutations. Documented limitations remain: coarse best-effort cache throttles,
minute-sampled memory rather than instantaneous peaks, limited provider-log samples,
and the absence of later note/editor/guest features. See the milestone evidence for
actual hosted measurements and post-fix deployment verification.
