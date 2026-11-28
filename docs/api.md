# JSON API reference

The Django application serves these routes under `/api/`. Obtain `csrf_token` from the same-origin CSRF endpoint and send it as `X-CSRFToken` with unsafe requests. Refresh it after a session transition. Note, folder and account Settings operations use the current Django session.

| Path | Methods | Purpose |
| --- | --- | --- |
| `health/` | GET | Read service health. |
| `auth/csrf/` | GET | Bootstrap the CSRF token. |
| `auth/session/` | GET | Read signed-in status, account type and expiry. |
| `auth/signup/`, `auth/login/` | POST | Submit username and password. |
| `auth/logout/` | POST | End the current session. |
| `auth/demo/`, `auth/demo/end/` | POST | Start or resume a guest workspace, or delete the current guest workspace. |
| `auth/change-password/` | POST | Submit current and new passwords. |
| `auth/account/` | DELETE | Submit the current password and explicit confirmation. |
| `notes/` | GET, POST | List/search summaries or create a note. |
| `notes/{note_id}/` | GET, PATCH, DELETE | Read or edit a note or permanently delete a trashed note. |
| `notes/{note_id}/trash/`, `notes/{note_id}/restore/` | POST | Change Trash state. |
| `folders/` | GET, POST | List or create owned folders. |
| `folders/{folder_id}/` | PATCH, DELETE | Rename or delete an owned folder. |

Note reads return a strong revision ETag from the application. Existing-note mutations require that tag in `If-Match`. A missing precondition returns 428 and an older revision returns 412. Notes contain validated editor JSON with server-derived search text. A foreign or missing note produces the same 404 response.

Note summaries and full responses include the boolean `is_favourite`. New notes start with `is_favourite` set to `false`. To change it on an active note, send `{"is_favourite": true}` or `{"is_favourite": false}` in a note PATCH with the current `If-Match`. A successful change advances the revision and `updated_at`. Moving, trashing and restoring a note preserve its favourite state.

`GET /api/notes/?view=favourites` lists the current owner's active favourites. The `q` parameter searches titles and body text. The `folder` parameter accepts an owned folder ID or `none` for unfiled notes. The list returns up to 25 notes in most recently updated order, with ties ordered by note ID. Favourites also appear in the ordinary active and folder lists.

The reference follows the [Django URL table](../backend/src/config/urls.py). The shipped handlers use native Django functions, so this release supplies a route reference and executable contract checks. The plan's generated OpenAPI schema remains follow-up work. [Account checks](../scripts/account_check.py) · [Note checks](../scripts/notes_check.py)
