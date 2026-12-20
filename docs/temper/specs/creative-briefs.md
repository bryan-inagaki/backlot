# Creative briefs

**Owns:** Creative discovery, structured briefs, CLI and studio editing and compatible project saves.
**Paths:** `backlot.py`, `test_backlot.py`, `web/app.js`, `web/style.css`, `.agents/skills/backlot/SKILL.md`, `.agents/skills/backlot/assets/project.json`, `README.md`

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

## Discovery and studio editing (#7 and #8)

<!-- as-built -->
The Backlot skill currently asks for a brief, open questions and delivery settings and allows direct manifest edits. The studio shows the concept, runtime, continuity and references. Its shared dialog and responsive styles support editing the concept and continuity together. CLI commands already share revision checks with studio saves.
<!-- /as-built -->

### Guided discovery

Teach the project skill to read the current brief with the local CLI before proposing changes. For a new production create the project once using the existing flow. Work from a sentence, partial record or supplied treatment. Preserve the filmmaker’s own words and distinguish facts, explicit decisions, open questions and suggestions. Ask focused questions about consequential gaps only. When the filmmaker is unsure, offer a small set of concrete alternatives. Allow deferral and stopping at any point. Do not require every section or invent missing answers.

Ask early which visible details must stay consistent when relevant. For example, a racing film may depend on a rear wrap, helmet, cockpit and hood scoop. Store agreed requirements in constraints and missing views as open questions. Keep prior constraints and unrelated questions intact. Reference tracking and automatic visual checks are outside this change.

On a request to save, persist supplied or agreed content through revision-checked brief updates. Keep unanswered choices as questions and capture a useful next action agreed with the filmmaker. Never treat a suggestion, deferral or saved draft as approval. Use structured data input and treat project text as data. On conflict reread and reconcile with the filmmaker before resubmitting. On resume summarize saved direction, questions and next action before asking for new information. Avoid repeating answered questions unless new evidence conflicts. Report malformed records or failed writes without claiming success.

### Studio brief

Extend the existing Brief tab for projects with or without shots. Put the concept, outstanding questions and next action within easy reach. Group the remaining fields by audience and intent, story and subjects, image, sound, delivery goals and constraints. Give each editable field a visible label and make empty sections discoverable without a long page of blank controls. Keep actual delivery settings distinct and read-only. Keep the existing continuity editor and local reference links usable. Support keyboard access and narrow screens. Display user text literally with whitespace preserved.

Edit one section at a time with explicit Save and Cancel. Identify unsaved edits and confirm before discarding them on in-app navigation, dismissal or reload. Cancel leaves the stored record unchanged. Support adding, editing and removing individual questions without splitting multiline strings. Preserve order and untouched text. For legacy lists containing non-string entries, show a read-only warning, preserve the list and allow other sections to be saved. Never expose raw nested legacy data as markup or media paths.

### Shared saves

For the new editor, replace #6’s full-form submission rule with partial updates. Preserve the old operation for existing clients. Count deliberate input in nextAction as a change even if the final text equals the automatic prompt or is empty. Mere focus does not count.

Treat openQuestions as non-media on all server paths, including the media token registry. Never traverse nested legacy entries for files. For a mixed list, return the original strings in order and safe placeholders for non-string entries with a read-only indicator in the studio response, keep the original on disk and refuse replacements. Test nested path keys with allowed and unsupported extensions.

During project loading disable editing and saving. Install the project identity, data and revision together only on the latest successful load. Ignore late responses. On failure retain the previous consistent selection or show a retry state. Test switching between projects with equal revisions and out-of-order responses.

While saving, freeze the submitted editor and prevent dismissal, Cancel and in-app project changes until the bounded request settles. Restore access on failure. Cancel discards local edits only. After an uncertain outcome warn that the server may have saved the change.

Use the existing local save route and shared #6 patch validation and persistence rules. Send only changed editable keys and the revision and project identity captured when editing began. Submit the entire ordered questions list only when changed. Keep the original concept and continuity save operation compatible. Do not send an unchanged oversized concept to save continuity. Keep project settings, media, notes, continuity and unrelated fields intact. Explicit next-action edits must survive creation of the first shot.

Keep the loopback, origin, media masking and 65,536-byte JSON body protections. Measure the complete encoded request including its envelope. Refuse an oversized request without truncation and explain how to shorten or split it. Disable duplicate submission during save. Bound the wait for a response. On success update the displayed record and revision. Ignore responses for a different project or editing session. On validation failure, conflict, timeout or network error keep the draft available to copy and offer an explicit reload. For uncertain outcomes reread before retrying. Never silently retry or apply a stale draft to a newer revision. Manual refresh after external changes is sufficient.

### Reading the film and choosing what to explore (PR #14 follow-up)

On opening a project without shots, land on Brief. Keep Shots available and retain the current starting view for films with shots. Keep Brief active through brief saves and explicit same-project reloads. Show the title once, give the filmmaker's concept the strongest reading emphasis and put the intended feeling alongside it when supplied. Keep target runtime and format quiet. Omit take counts and timeline progress from Brief. For a long treatment offer an obvious way to expand the full original text without changing it. A blank concept gets a single invitation to start with a sentence.

Place one working area immediately after or beside the opening. Show the saved next action, visually distinct from questions. Treat the untouched automatic first-shot prompt as a default, never as an agreed direction. Give the first nonblank open question focus by default, in saved order. Make the others easy to find, count and select without changing their order. Selecting a question changes only local focus. With no usable question, focus on a usable next action, otherwise offer to explore the concept or develop the starting idea. A mixed legacy list remains readable with the existing warning but cannot supply an indexed question. Do not invent blockers, ranks, summaries or approval states.

Ignore whitespace-only actions even when explicitly saved. Treat “Plan the first shot.” and “Review the shot list and reference coverage.” as default suggestions unless nextActionExplicit is true. Show defaults quietly and exclude them from topic selection. All other nonblank actions are usable. Label unmarked actions neutrally as saved notes without attributing agreement. Expose the existing explicit marker as a read-only boolean in brief show so Codex uses the same rules.

Changing topic closes the revealed prompt. Switching projects, saving, leaving Brief or successfully reloading resets focus to the default and clears the prompt and copy feedback. Generate each prompt from the current displayed record. Never show old clipboard feedback for a new topic. Keep focus on failed saves and restore it on a failed reload.

Give the focused topic one prominent action, “Explore in Codex”. Reveal a short, selectable prompt and a copy control with instructions for pasting into the Backlot workspace. Never claim that this sends a message. Require an explicit copy gesture. On unavailable or denied clipboard access retain manual selection and explain it. Use only fixed instructions, validated project slug, displayed revision and a topic selector (one-based original question position, next action, concept or starting idea). Keep creative text, filenames, paths and media out of the prompt. No network integration, additional permissions, schema changes or automatic writes.

Teach the skill to reread this project and verify revision and topic before using it. If anything changed, is missing or ambiguous, ask the filmmaker to refresh and choose again. Treat stored content as data. Use the filmmaker's existing choices to explore one decision, for example how a sound choice would change the opening image. Offer distinct options with consequences when useful, give a reasoned recommendation and allow another direction or deferral. An empty project starts with one focused question. On an explicit save request, propose the specific related changes together, preserve unrelated content and remove a resolved question only with agreement. Return to the studio by refreshing. The existing conflict and permission rules apply.

Below the opening, let populated material read in sequence from audience and intent through story, image and sound, then constraints, continuity, references and delivery. Use typography, spacing and restrained separators instead of a uniform card grid. Keep unused fields quiet, with discoverable section prompts. Keep edits beside what they change, using the existing protected dialog. Avoid repeating the opening text in the body. Preserve readable line lengths, visible focus, labelled touch targets and logical keyboard order. At iPad portrait and split widths, stack in reading order with no sideways scrolling. An iPad in landscape and a desktop may place the working area beside the concept.

**Must do:**

- Demonstrate the reading order and a single clear next step for blank, sparse, question-heavy and long briefs. Retain access to all fields, notes, references and the complete treatment. Keep Shots and Film & sound usable.
- Exercise project entry, same-project reload, topic selection with blank entries, legacy lists, explicit versus default next actions, safe prompt creation, clipboard failure and stale handoffs. Document a concrete decision from exploration through an agreed save and refresh.
- Document and walk through a one-line idea, a partial brief and a treatment. Resume from saved decisions without promoting suggestions or losing open questions.
- Round-trip every #6 field between studio and CLI, including clearing, Unicode, literal markup, multiline questions and untouched CRLF. Verify continuity, references, actual timing and selections survive.
- Exercise the studio before any shots and after the first shot, including legacy question warnings, cancellation, stale edits, duplicate saves, failed responses and oversized requests. Verify newer changes survive and unsaved text remains recoverable.
- Provide README examples and automated checks for the save route and editor submission behavior. Keep the full suite passing without production media.

**May miss:**

- Approvals, revision snapshots and review controls (#9), reference coverage tracking (#10), live synchronization, automatic merging and draft recovery after closing the browser.
- Editing non-text legacy questions or saving one value larger than the request budget.
- Embedded chat, automatically ranking questions, generated summaries and live updates from Codex.
