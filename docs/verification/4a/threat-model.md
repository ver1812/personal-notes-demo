# Personal Notes threat model

**Scope.** A public portfolio demo for fictional notes. Assets include note and
folder content, drafts, passwords, session and CSRF tokens, database credentials,
and service availability. Relevant threats include anonymous traffic, a signed-in
account trying to reach another workspace, untrusted pasted rich text, stale
browser tabs, and accidental exposure through logs.

| Boundary | Controls and residual risk |
| --- | --- |
| Browser → Render → Django | HTTPS, HSTS, host validation and an explicit Render edge trust policy. The app uses host-only Secure cookies in production, an HttpOnly session cookie and SameSite=Lax. Private API responses use no-store. Browser sessions remain sensitive to a compromised device or extension. |
| Django → PostgreSQL | The application checks the session and scopes records to their authenticated owner. Foreign and missing note IDs produce the same result. The connection uses certificate and hostname verification with channel binding. Operators with database access can read stored note content. |
| Browser content → editor → storage | Django validates the full rich-text document against a small schema, bounds request size, text, nesting and node count, and derives search text. Tiptap limits paste and rendering to supported elements and safe links. A restrictive CSP adds a browser boundary. Following an external link still opens an external site. |
| Runtime configuration → logs | Credentials live in runtime settings. Application logging suppresses request and exception values, and Gunicorn access logging is disabled. The assessment samples application behavior and selected provider output. Provider-wide logging and retention are outside that sample. |

**One note read.** The browser sends its session cookie over HTTPS with
`GET /api/notes/{id}/`. Django resolves the session. Inside the endpoint's
transaction, the app locks the account row and rechecks active status, account
and session deadlines, and the session authentication hash. The note query is
scoped by both owner and UUID. The response returns the note and its strong
revision ETag, with private cache controls.

**One note write.** An authenticated `PATCH /api/notes/{id}/` carries a CSRF
token and the last acknowledged ETag. The server locks and rechecks the account,
finds and locks the owned note, then checks the precondition. It rejects
unsupported content or a stale revision before persistence. A valid change
stores canonical JSON and derived plain text, increments the version in the same
transaction, and returns the new ETag. Browser autosave retains an unacknowledged
draft on conflict or failure.

**Account lifecycle.** Anonymous entry first obtains a token from the same-origin
CSRF endpoint. Django checks it on unsafe signup, sign-in and guest creation
requests. Authentication rotates session and CSRF state. Registered sessions have
a 12-hour deadline, and registered workspaces expire 30 days after creation or
the last successful sign-in. Guests expire after 24 hours. Expiry denies access
before bounded cleanup removes data. Registered Settings submits the displayed
username and checks it against the locked current account before changing a
password or deleting an account.

**Known limits.** Drafts live in memory and can be lost on a browser crash.
Some hosting proxy responses carry weak ETags, which the app rejects for
conditional writes. Admission limits and best-effort throttling limit ordinary
load. Distributed abuse or free-tier interruptions can make the demo unavailable.
The application provides account isolation and server-side privacy. Storage
remains readable to authorized operators.
