# 3C — Interface polish and demo rehearsal

[Issue #17](https://github.com/ver1812/personal-notes-demo/issues/17) ·
[PR #18](https://github.com/ver1812/personal-notes-demo/pull/18) ·
[Independent review](review.md)

## Changes and checks

- Keyboard navigation can skip to the workspace. Opening a note moves focus to
  the editor's Back control, and closing or deleting a note returns focus to
  the list. A completed request respects focus that has moved to another control.
  Escape closes Link and folder forms and returns focus to their opening control.
- The folder picker waits for **Move note**, so arrow keys can browse choices
  without filing a note. Search announces the result count. Trash displays
  the complete title as a wrapping heading and labels the body read-only.
- The help text uses higher contrast. The revised muted text measures 6.12:1 on
  white and 5.76:1 on the page background. The blue focus outline measures
  5.22:1 on white. The checked action controls use a 44px minimum height.
- On 28 November 2026, all ten Chromium journeys passed locally in 20.1 seconds
  on reviewed candidate `b6a9040eec92746ed087e033026b442eb3d36021`. The new
  keyboard journey starts a guest, creates and formats a note, moves it,
  reloads, searches by body text, trashes it, restores it and checks focus after
  permanent deletion. The existing tests cover guest isolation, pending saves
  on narrow Back, failed saves, conflict recovery and note quota.
- An interactive second-browser smoke on Firefox 159.0 in Linux ARM64 at
  390×844 checked opening, typing, Back and focus return, a middle folder
  choice, reload, Trash, restore and End demo. The follow-up on the final
  candidate also verified full wrapping of a long Trash title, zero horizontal
  overflow, and successful restore and guest cleanup.
- The Neon connector confirmed the existing project is on PostgreSQL 17.
  Tests ran against isolated Compose databases or normal hosted app paths.

## Sample-data captures

Desktop and mobile browser viewports were 1440×900 and 390×844. Full-page captures
also show content reached by scrolling.

- [Desktop editor with a long title](desktop.png)
- [Mobile search results](mobile.png)
- [Empty folder and list focus](empty-folder.png)
- [Read-only Trash title on mobile](trash.png)
- [Full-quota message](quota.png)
- [Failed-save recovery](failed-save.png)

Run the complete isolated browser suite with `python3 scripts/writing_check.py`.
Use `--rehearsal-only` to run only the keyboard journey with one guest and an
explicit End demo. Passing a hosted HTTPS origin uses an ordinary guest slot.

[Candidate PR CI](https://github.com/ver1812/personal-notes-demo/actions/runs/46179728299)
and [push CI](https://github.com/ver1812/personal-notes-demo/actions/runs/46179722188)
passed all five jobs. SonarCloud passed. The focused one-guest mode also passed
locally, including confirmation and guest cleanup.

## Hosted and owner rehearsal

On 28 November 2026 the owner confirmed the manual deployment and reported
that the demo looked OK after being invited to create, file, trash and restore
a sample note. That was the owner feedback for this increment.

- The hosted shell served `index--F3eKrMg.js` and `index-DLguOtkq.css`, matching the
  reviewed candidate. The real HTTPS health, routes, redirects and security
  headers passed `python3 scripts/hosted_check.py`.
- The focused Chromium rehearsal passed on actual HTTPS in 18.4 seconds. It
  exercised the 1440×900 and 390×844 keyboard journey, focus and save behavior,
  and confirmed End demo for its single disposable guest. The hosted command
  was `python3 scripts/writing_check.py --rehearsal-only https://personal-notes-demo.onrender.com`.
