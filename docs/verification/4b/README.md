# 4B release verification

The release candidate is `181a47764de2d3e343a23f4fd98a5220cc87361d`. Its application, build and dependency files match the 4A security-reviewed candidate. The release checkout adds the reviewer README and [reference for the shipped JSON API](../../api.md). [Issue #21](https://github.com/ver1812/personal-notes-demo/issues/21) · [PR #22](https://github.com/ver1812/personal-notes-demo/pull/22) · [4A assessment](../4a/README.md)

## Clean checkout and deployment

- An exact Git archive started on an isolated local Compose project using `docker compose up --build --wait`. The app shell and health endpoint responded, and all 70 Django tests passed with local PostgreSQL. Compose removed the disposable database after verification.
- The existing Render service deployed the candidate on 28 November 2026. Its startup log reported completed migrations. The public HTTPS shell served the JavaScript and CSS named in that build. The real-origin check passed for certificate verification, redirects, deep navigation, assets, security headers and safe missing routes. [Render deploy](https://dashboard.render.com/web/srv-dbt2jegae00c739fu7u0/deploys/dep-dc5j8q61egvs73c5d050) · [Candidate push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/46184538253) · [Candidate PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/46184716259)
- A registered fictional account saved a note before deployment. Signing in again after deployment retrieved the same title and editor document. The hosted checks also verified Secure session and CSRF cookies, a 401 with sign-in guidance for anonymous calls, a 400 with field guidance for invalid content and a 409 with reload guidance for stale Settings. The test account was deleted and its session ended.
- The clean Chromium rehearsal passed in 19.9 seconds on desktop and mobile layouts. It verified keyboard entry, writing and formatting, filing, reload, body search, Trash, restore and End demo cleanup.

## Independent release review

A fresh GPT-6.2 Astra reviewer compared the exact candidate, threat model, tests and hosted verification evidence, including the Chromium rehearsal log. The reviewer found no material release blocker and approved tagging the deployed SHA. [GitHub release](https://github.com/ver1812/personal-notes-demo/releases/tag/v0.1.0)

## Reviewer walkthrough

Open the public [demo](https://personal-notes-demo.onrender.com), allow time for a free-service cold start, and select **Try demo**. Write and format a fictional note, move it into a folder, reload, search for a word in its body, then trash and restore it. Select **End demo** to erase the temporary workspace. This walkthrough works for reviewers without GitHub access. The repository and its release are private at the owner's direction.
