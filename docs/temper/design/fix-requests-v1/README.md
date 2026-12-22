# Fix requests and review panel · approved mock v1

[Studio requirements](../../specs/creative-briefs.md#review-panel-and-fix-requests) · [Layout](web/index.html.txt) · [Styles](web/style.css.txt) · [Interactions](web/app.js.txt)

The filmmaker approved this mock on desktop on 2026-12-21 and waived a separate iPad mock pass. These are the exact tried files. They were built on the #30 Studio. Compare the open shot panel, shot tile badges and Feedback page with them. Keep the [unified workspace](../unified-v6/README.md) and the [external update states](../updates-v1/README.md).

## Prototype only

Leave out the `#panel`, `#notes` and `#feedback` address shortcuts, the `mockStart` function and code left over from the earlier More menu and source tabs. The owning spec wins where it differs from the mock. A parked draft keeps whether it is a note or a fix request. The timing warning stays visible while Undo is offered. A choice counts as in the film only when it is valid. Picking a take on a shot with no choice leaves its tile alone. A long shot direction expands in place. A closed Needs work flag can be undone and reopened.

## Compare the workflow

Use the [isolated fixture format](../studio-v5/README.md#review-the-reference) with a five-take shot and a single-take shot. Never use production projects or commit media.

1. Open the five-take shot. Switch between the board, pre-vis and takes in the one strip. Check that the strip, decision row and note field do not move.
2. Request a fix on the take in the film. Check the take stays in the film, the tile keeps its picture and gains a badge, and the strip marks the take.
3. Add a second fix and a plain note. Mark one fixed and check the count, the crossed-out text in place and Undo. Discard the other and check the badge goes. Leave and return to find both under the collapsed line.
4. Use In film, Reject and Undo. Put another take in the film and check the badge follows it.
5. Open Feedback. Check fixes on the current film, the collapsed line for other takes, closed fixes and notes. Follow a row back to its take.
