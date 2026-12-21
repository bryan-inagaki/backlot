# Unified Shots · v6

[Studio requirements](../../specs/creative-briefs.md#unified-shots-workspace) · [Layout](web/index.html.txt) · [Styles](web/style.css.txt) · [Interactions](web/app.js.txt)

The filmmaker preferred this version over the separate overview and shot rail. The three files are the exact tested prototype, archived as text. Use them to compare layout, hierarchy and interaction. Follow the owning spec for project saves, missing sources, historical records, tracked corrections, draft recovery and accessibility.

## Compare the workflow

1. Open Shots. Scan the ordered grid. Change one tile from Storyboard to Pre-vis without opening a player. Confirm neighboring tiles retain their sources.
2. Open a five-take shot. The player expands above the grid. Preview B while A remains in film. Confirm the outline moves, the film badge stays on A and the tile continues to reflect its source. Type a draft on B.
3. Jump straight to the next shot. Try a single take, then return to B. Check the draft. Save it and verify its target. Use B in film and undo the change. Confirm project history in the real Studio.
4. Try all four sequence views while expanded. Inspect a different source inside a preset. Return to My mix, check the original sources and reload. Confirm the saved mix is independent of the chosen takes.
5. Scroll to the last row. Collapse by button, same tile and Escape. Check focus, scrolling and drafts. Reopen from Feedback and verify the exact take. Check a missing source and a shot without a choice.

Compare with 16 typical tiles at 1440×900, 1280×720, 1194×834 and 1024×768 (four columns), and 768×1024 and 744×1133 (three columns). Check two complete rows with the player expanded. Test the actual iPad separately from WebKit emulation. Long labels, zoom and smaller windows may require scrolling. Keep actions reachable.

## Replaying the design reference

Use an isolated trusted local fixture. Serve the archived index, stylesheet and script as /, /style.css and /app.js with their normal content types. Supply /project/film as described by the [sample fixture](../studio-v5/README.md#review-the-reference). Use simple trusted labels, existing local assets and complete sources for this mock. Never point prototype code at production projects. Keep private media and addresses outside Git.

The reset control, hardcoded sample mix, mock storage of notes and decisions, and insertion of fixture text as HTML are prototype conveniences. Keep them out of Studio. The approved controls and save protections in #29 remain in force.

## Follow-ups

**Play sequence** in the mock demonstrates a future PR. Keep its place beside the view switches when implemented. Specify planned frame timing, source gaps, media stalls, audio and transport separately before building. The prototype’s muted playback at clip length does not decide these questions.

Then continue #21 for external updates without disturbing the workspace and #22 for deliberate replacement comparison and provenance. Neither issue closes here. Resolve #22’s wording about separate approval and choice before building replacements.
