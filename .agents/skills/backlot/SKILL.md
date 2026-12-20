---
name: backlot
description: Start or resume a Backlot film project, plan shots and previs, track continuity and revisions, or prepare an approved cut for review and delivery.
---

# Backlot

Read the workspace AGENTS.md before any media work. Follow its per-video approval, upload, price and failure rules, including local previews. Never infer generation permission from a selected shot, a saved approval record or a storyboard decision.

## Start or resume

For a new production, use the dashboard or run `python3 backlot.py new <slug> "<title>"` under the Backlot root. This initializes `projects/<slug>/project.json` from [the template](assets/project.json) with a default target of 60 seconds at 24 fps. Update these defaults to match the brief. Use a unique slug and never overwrite an existing project. Record the brief, known delivery settings and open questions. For an existing film, read its file and check the selected media paths. Resume at the requested stage. Keep project paths relative when possible. Keep credentials, private payloads and signed URLs out of the manifest.

## Plan

1. Inventory available references. Record the subject, angle, date or event and what each image establishes. Flag missing or contradictory views before relying on them. Distinguish observed details from estimates.
2. Break the brief into timed shots. Assign stable shot IDs. For each, describe the visible action, subject movement, camera placement and movement, lens, sound and reference IDs. Use inclusive start and exclusive end frames. Check the total including bumpers.
3. Present one storyboard frame per shot. For spatially complex scenes, use local 3D previs with plausible scale and lens movement. Compare a representative previs frame with its look reference. Review motion on one demanding shot early. The previs controls blocking, camera and timing. The look references control appearance.

## Review and finish

- Save each take as a separate revision with its source, path, settings, cost if known, review status and feedback. Preserve originals. Change the selected revision only on the user's decision. Keep rejected experiments out of assembly.
- Compare local corrections at playback speed and across adjacent frames, especially fast turns, changing light and occlusions. Test the hardest short passage before applying a complex effect throughout a film. Explain visible limitations and preserve a route back to the selected take.
- Keep music, effects, dialogue and the mix separately selectable. Verify selected shot durations against the timeline after retiming. Record picture and audio versions independently for every export.
- Verify the actual output's frame count, duration, audio and cut boundaries before delivery. Save the next action and unresolved decisions so the project can resume in a fresh chat.

## Local review desk

Use the [Backlot commands](../../../README.md) to link existing references, storyboards, previs, stems, mixes and exports. Register each existing take with `python3 backlot.py attach <slug> <shot> <take> <path>`. Run `python3 backlot.py check <slug>` before handoff. Preserve the manifest structure and increment revision on direct edits. Refresh the dashboard after external changes.
