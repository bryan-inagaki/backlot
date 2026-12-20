# Creative briefs

**Owns:** Structured brief data, local brief commands and compatible project saves.
**Paths:** `backlot.py`, `test_backlot.py`, `web/app.js`, `.agents/skills/backlot/assets/project.json`, `README.md`

## Structured brief and CLI (#6)

First increment of [Epic #2](../creative-briefs-roadmap.md). Only #6 closes here. A filmmaker can capture an idea, revise it locally without media and resume from the saved decisions.

### Record

Keep one local project.json. The existing brief string holds the concept or original treatment verbatim. Add optional plain-text fields for intent, audience, desired emotional response, story beats, characters and subjects, locations, visual style, cinematography, lighting, sound, music, dialogue, duration goal, aspect ratio, delivery requirements, constraints and exclusions. Report actual delivery settings separately on CLI reads. Creative goals do not change the timeline, frame rate, target frames or exports. Keep the existing ordered openQuestions list and nextAction as editable working notes.

Keep the existing project format with additive fields. New projects start with empty optional creative values. Missing optional fields on old projects read as empty without rewriting the file. Use empty working notes when absent and revision zero when absent. Preserve unknown fields at every level, existing continuity, references with or without IDs, stage, shots, selections, mixes, exports and history. No bulk migration. Retain the existing studio concept and continuity editor and its save format. Editing there must leave structured fields intact.

Questions are ordered strings with embedded line breaks preserved. If a legacy list contains non-string entries, preserve the whole list, warn on read and refuse list replacement while allowing other edits. Reject malformed known brief fields with a useful error, without coercion or silent repairs.

Limit studio work to compatibility. Compare each existing editor control against its initial displayed value. When unchanged, submit its original stored value, including leading line breaks, CRLF and continuity entry boundaries. Adding the first shot may replace the automatic “Plan the first shot.” prompt or an absent next action. Preserve any user-saved next action, including an explicit empty value. Track explicit updates separately so even an edited value identical to the prompt survives.

### Local commands

Document and support these commands alongside the existing CLI.

- `python3 backlot.py brief show PROJECT` prints JSON containing the project revision, concept, optional fields, working notes and actual delivery settings. Document the editable keys. Exclude unrelated project data, media paths and history. Send warnings to stderr.
- `python3 backlot.py brief update PROJECT --revision N` reads one UTF-8 JSON object from stdin with only changed editable keys. Replace supplied text or the entire questions list. Empty strings or an empty list clear values. Keep omitted values byte-for-byte in decoded text, including whitespace and Unicode. Never interpret text as commands. Return the new revision as JSON.

Reject empty patches, invalid JSON, duplicate or unknown keys, wrong types, invalid revisions, attempts to write protected fields and payloads over 65,536 bytes including whitespace. Bound the read. Preserve existing oversized values on unrelated edits. Explain how to submit a smaller patch. Errors return nonzero and actionable diagnostics without printing the payload. Validate project IDs using the existing project boundary. Keep server origin, loopback, media masking and request limits intact. No new HTTP endpoint or media operations.

### Persistence

Require the current revision on brief updates and existing studio saves. Under one bounded cross-process write lock per project, reread the latest project, validate, apply the change, advance revision once and atomically replace the file. Include studio mutations and existing link and attach writes in the same protocol, preserving their CLI syntax. Avoid holding a lock during external media processing. Revalidate against the latest project at commit. Stale edits must fail and direct the user to reread before trying again. Invalid input, contention timeout or failure before replacement leaves the committed record unchanged. After interruption, a read returns the whole old or new record and further writes remain possible. Document unsupported concurrent manual edits.

Stored and submitted revisions must be nonnegative integers. Reject booleans, floats and strings in JSON. Only an absent stored revision defaults to zero. Validate before comparing or writing.

When preparing an attachment outside the lock, use a unique thumbnail per attempt. A losing concurrent attach or failed save must never overwrite or remove a committed thumbnail. Test two different sources racing for one take ID and verify that only the winner's media and thumbnail are linked.

**Must do:**

- Round-trip a partial and a complete brief with every section, multiline questions, Unicode and explicit clearing using documented CLI examples without media.
- Read a legacy project unchanged. Alternate CLI and existing studio edits while preserving working notes, unfamiliar data and editorial selections.
- Test stale and concurrent writers, invalid data, request boundaries, lock timeout and interrupted saves without losing committed changes. Existing review tests pass.

**May miss:**

- Guided discovery and the structured studio editor (#7 and #8), plus approval states, snapshots and review controls (#9).
- Editing non-text legacy questions, sending a single oversized field, changing project creation recovery and coordinating manual file edits.
