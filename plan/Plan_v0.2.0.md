# Personal Notes v0.2.0 implementation plan

**Status** · Released on 28 November 2026. [Approval](https://github.com/ver1812/personal-notes-demo/pull/24) · [Deployment verification](../docs/deployment/v0.2.0.md) The starting point is the deployed [v0.1.0 release](https://github.com/ver1812/personal-notes-demo/releases/tag/v0.1.0).

**Release demo** · Open a demo note, mark it as a favourite, find it in Favourites after a reload, then download that note and open the text file. Remove the favourite and confirm the note is still in its original folder.

**Release scope** · Favourites and single-note plain-text export for guest and registered workspaces. Bulk export, rich-text export, end-to-end encryption and other deferred features stay in the backlog.

| Increment | Depends on | Result |
| --- | --- | --- |
| 1A · Favourites data and API | Merged plan | Saved favourite state and an owner-scoped list |
| 1B · Favourites in the workspace | 1A | Users can mark, find and unmark favourites |
| 2A · Export one note | Merged plan | A browser download of the open note as UTF-8 text |
| 3A · Verify and release | 1B and 2A | Verified deployment and a tagged v0.2.0 release |

Build 1A and 1B in order. Build 2A in parallel on its own branch and reconcile the shared editor actions during integration. Start 3A once both features are integrated. Use a linked issue, a short-lived branch and a reviewed PR for each increment. Record the tested commit, commands, results and any outstanding checks in the PR. Check off work once its exit criteria have been verified.

## 1A · Favourites data and API

- [x] Add a non-null boolean `is_favourite` to notes with a default of false. Migrate existing notes to false and return the field in summaries and full note responses.
- [x] Accept a JSON boolean `is_favourite` on the existing note PATCH. New notes start unstarred. Reuse the owner lookup, CSRF protection, transactional update and strong `If-Match` check. A favourite change advances the note revision and follows the existing updated timestamp behaviour. Preserve the flag on moves, Trash and restore.
- [x] Add `view=favourites` to the existing list endpoint. Return only the current owner's active starred notes. Apply existing search, folder filters, ordering and limits. Keep favourites visible in their ordinary All notes and folder views. Update the API reference.
- [x] **Exit check** · Test migration with a pre-existing note and run the note API suite on PostgreSQL. Cover both boolean values, invalid types, response fields, title/body search, folder filtering, Trash and restore, cross-account isolation, and missing or stale revisions. Confirm an accepted toggle leaves the title, content and folder intact.

## 1B · Favourites in the workspace

- [x] Add Favourites to desktop navigation and the narrow view selector using `/workspace/favourites`. Keep search and note opening behaviour consistent with All notes. Hide New note in Favourites and show an empty state when there are no favourites. Use a separate no-results message for searches.
- [x] Add a keyboard-accessible Favourite toggle to the active note's editor actions. Use a stable accessible name and pressed state, show pending and failure feedback, and update the visible state only after the server confirms. Show a favourite indicator in ordinary active-note lists. Trash keeps its existing restore and delete actions.
- [x] Use the existing draft controller and note-action flow. Flush pending changes before toggling and use the latest acknowledged revision. Preserve unsaved text if a save or the toggle fails, and keep the existing conflict recovery. Update the detail cache and invalidate the workspace's note lists after success. Unfavouriting from Favourites returns to that list and moves focus to the next available note or the list heading.
- [x] **Exit check** · Exercise the flow in desktop and narrow Chromium, including keyboard navigation, search, folder retention, reload, unfavouriting, and starring with a pending edit. Verify a failed or stale mutation preserves the draft and does not show a successful toggle.

## 2A · Export one note

- [x] Add **Export as text** to the open note's editor actions for active notes and owned read-only notes in Trash. Export the title and plain-text body currently shown, including an unsaved draft, so users can keep a copy even after a save failure. Present the export as a copy of the current text and keep save status visible. Workspaces with an ended session use their existing draft recovery flow.
- [x] Reuse the existing draft-to-text helper and create a UTF-8 `text/plain` download in the browser. Separate the title and body with a blank line when there is a body. Derive the filename from the trimmed title, replacing path separators, control characters and reserved filename punctuation, trimming trailing dots and spaces, and limiting the stem to 80 Unicode code points. Fall back to `Untitled note.txt` for an empty or unusable stem and prefix reserved device names with an underscore. Revoke the temporary object URL after triggering the download.
- [x] Export exactly the open note. Keep text export local to the browser and leave note content, revision and save state untouched. Explain the plain-text format in the action label and surface a browser download failure if the app can detect it.
- [x] **Exit check** · Verify browser download bytes for Unicode, multiline formatted content, an empty body and safe filenames. Test an unsaved draft and a note in Trash. Switch between two notes and confirm the exported file contains only the selected note. Verify export makes no API request and leaves save status unchanged.

## 3A · Verify and release

- [x] Run the existing CI checks and review the new migration, owner scoping, revision handling and draft preservation. Rehearse the combined flow with disposable sample data and exercise the existing create, edit, search, move, Trash and restore journeys.
- [x] Deploy the reviewed commit to the existing Render Free service and Neon database. Verify the migration preserves existing notes, check favourites persistence after reload and confirm the export downloads over hosted HTTPS. End the test guest session. If a deployment check fails, hold the tag and fix forward or redeploy the last known-good compatible build. Verify that compatibility before relying on rollback and retain the additive column during an application rollback.
- [x] Record the deployed SHA, date, checks and limitations in project status and release notes. Tag that SHA `v0.2.0` and publish the GitHub release after hosted verification passes. Carry forward the known proxy ETag limitation where it affects existing-note mutations, including favouriting.
