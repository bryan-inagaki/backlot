# Studio v5 · historical reference

The [unified v6 workspace](../unified-v6/README.md) supersedes this layout, checklist and proposed scope. Use v6 for PR #29. The material below documents the previous design.

[Owning requirements](../../specs/creative-briefs.md#feedback-on-the-viewed-take-26) · [Layout](web/index.html.txt) · [Appearance](web/style.css.txt) · [Interaction](web/app.js.txt)

The filmmaker chose this functional mock on desktop. The text files preserve the tested source byte for byte. Use it for hierarchy, controls and interaction. The owning spec governs project writes, accessibility, recovery, tracked work and cases the mock does not show. Never ship sample defaults, the reset button, browser-only project edits or the mock’s HTML interpolation in Studio.

## Review the reference

Use an isolated, trusted local fixture only. The mock assumes simple, safe literal IDs and titles, valid choices and complete sources. Keep it off the production origin. In a disposable local preview, serve the three text files without the final .txt at /, /style.css and /app.js respectively, with their normal content types. GET /project/film supplies a record like this. Use existing authorized local assets at the sample paths and a second shot with one take. No private media, account information or hostnames belong in this archive.

```json
{"shots":[{"id":"06","title":"Corner","duration":3,"storyboard":"/board.jpg","previs":"/blocking.mp4","selected":"v2","takes":[{"id":"original","poster":"/a.jpg","path":"/a.mp4","seconds":3},{"id":"v2","poster":"/b.jpg","path":"/b.mp4","seconds":3}]}]}
```

## Compare PR #29 with shot detail

1. Open a shot from the ordered list. Check the active row, player, source switch, navigation, take name, thumbnails and inline notes in that order. Try one take and five takes. A single take needs no picker.
2. With A in film, preview B. Check the gold outline moves and the green In film mark stays on A. Visit Storyboard and Pre-vis, then return to B. Leave a draft on B, inspect A and come back. Save on B. Only Use in film should make B the choice. Check Undo, reload and Feedback.
3. Use real Studio safeguards for missing sources, invalid choices and stale saves. The mock lacks tracked corrections, exceptional decisions and the server. Keep those accessible without bringing back a prominent approval or feedback step.
4. Compare against this snapshot at desktop and portrait and landscape iPad widths. Check readability, touch, keyboard, scrolling and correct targets. Record physical iPad feedback separately from simulator results.

## Proposed follow-ups under Epic #17

These are design targets for separate amendments. Each needs its own checks before shipping. Approval of #29 alone does not authorize the following builds.

### Next PR · All shots and view switches

Open Shots on an ordered grid reflecting the project’s existing order. Each tile identifies its source and alternate count. Opening a tile keeps the ordered shot rail. Return to the same place in the grid. Keep other project tabs reachable.

- **My mix** remembers a source type per project and stable shot ID in this browser across reloads. Use the current film choice for Takes. Default to a playable chosen take, then pre-vis, then a board, then a labeled placeholder with the shot description. A saved source that disappears gets a visible warning and labeled fallback, retaining the preference. Never promote an unchosen take. Reordering cannot move preferences to another shot. Missing storage leaves session-only preferences with a notice.
- **Boards**, **Pre-vis** and **Film picks** temporarily show one source type across the grid, shot navigation and sequence. Show a labeled gap when that source is absent. Keep per-shot controls in My mix. In a preset, inspecting another source in detail is temporary. Return to My mix to see the previous choices. Reload returns to My mix. Feedback links always open their exact target without rewriting preferences.
- Verify switching and reloading with incomplete, empty and reordered projects. Neither changing a view nor previewing a take writes a project decision. Explicit Use in film still updates the film pick. Keep notes and drafts on their original takes.

### Following PR · Play sequence

Preview the active view locally in order, including unfinished shots. Snapshot the order, sources and timing when playback starts. Use planned frames and project frame rate. Hold a board or labeled gap for its slot. Stop long clips at the slot boundary and hold the last frame for short clips. For missing, failed or stalled media offer a timed gap and a way to continue or exit. Flag invalid timing before starting. Provide pause, resume, previous, next and close. Stop at the end and release the player on exit. Preserve the starting view, drafts, project and exports. No rendering, generation or upload.

Check transitions, missing sources, different durations and interrupted playback. The prototype plays muted clips at source length. Confirm audio and timing at this milestone.

### Roadmap after the Studio work

Keep #21 focused on two-client synchronization and preserving playback, drafts and active views. Keep #22 focused on replacement provenance, comparison and deliberate adoption. Preserve standalone approval without selection. Resolve the wording of #22’s separate approval and selection requirement before implementing replacement decisions. No issue closes through this design reference.
