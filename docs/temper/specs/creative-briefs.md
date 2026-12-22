# Creative briefs

**Owns:** Creative discovery, structured briefs, CLI and studio editing, approvals, history and compatible project saves.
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

Keep the loopback, origin, media masking and 65,536-byte JSON body protections. Measure the complete encoded request including its envelope. Refuse an oversized request without truncation and explain how to shorten or split it. Disable duplicate submission during save. Bound the wait for a response. On success update the displayed record and revision. Ignore responses for a different project or editing session. On validation failure, conflict, timeout or network error keep the draft available to copy and offer an explicit reload. For uncertain outcomes reread before retrying. Never silently retry or apply a stale draft to a newer revision. For automatic updates and explicit draft reconciliation follow #21 below.

### Reading the film and reviewing open questions (PR #14 follow-up)

On opening a project without shots, land on Brief. Keep Shots available and retain the current starting view for films with shots. Keep Brief active through brief saves and explicit same-project reloads. Show the title once, give the filmmaker's concept the strongest reading emphasis and put the intended feeling alongside it when supplied. Keep target runtime and format quiet. Omit take counts and timeline progress from Brief. For a long treatment offer an obvious way to expand the full original text without changing it. A blank concept gets a single invitation to start with a sentence.

Place one working area immediately after or beside the opening. Show the saved next action separately from the questions. Focus the first nonblank question in saved order. Show position and total for nonblank questions and allow browsing them locally without writing, reordering, resolving or marking anything approved. Keep the full list available to read. For mixed legacy questions retain the warning and read-only list with safe placeholders. For these mixed lists show all entries directly without a count or carousel. Never infer type by comparing displayed text.

Ignore whitespace-only actions. Treat “Plan the first shot.” and “Review the shot list and reference coverage.” as default suggestions unless nextActionExplicit is true. Show defaults quietly. Label other unmarked actions neutrally without inferring agreement. With no questions emphasize only a nonblank, nondefault saved action if present. Otherwise lead with the concept or its starting invitation. Leave empty questions and actions accessible to edit without implying work is overdue.

Switching projects, saving, leaving Brief or successfully reloading resets question focus to the first available question. Bound each load request, including reading its body, to ten seconds. Restore controls and retain focus and unsaved text on failure or timeout. Keep the question and next-action edit controls local. No Codex button, clipboard handoff, routing to another application or implicit writes. The existing skill can still develop the shared brief in conversation independently.

Below the opening, let populated material read in sequence from audience and intent through story, image and sound, then constraints, continuity, references and delivery. Use typography, spacing and restrained separators instead of a uniform card grid. Keep unused fields quiet, with discoverable section prompts. Keep edits beside what they change, using the existing protected dialog. Avoid repeating the opening text in the body. Preserve readable line lengths, visible focus, labelled touch targets and logical keyboard order. At iPad portrait and split widths, stack in reading order with no sideways scrolling. An iPad in landscape and a desktop may place the working area beside the concept.

**Must do:**

- Demonstrate the reading order and a single clear next step for blank, sparse, question-heavy and long briefs. Retain access to all fields, notes, references and the complete treatment. Keep Shots and Film & sound usable.
- Exercise project entry, same-project reload, local question navigation, blank entries, legacy lists and explicit versus default next actions. Verify browsing never changes the saved project or requires Codex.
- Document and walk through a one-line idea, a partial brief and a treatment. Resume from saved decisions without promoting suggestions or losing open questions.
- Round-trip every #6 field between studio and CLI, including clearing, Unicode, literal markup, multiline questions and untouched CRLF. Verify continuity, references, actual timing and selections survive.
- Exercise the studio before any shots and after the first shot, including legacy question warnings, cancellation, stale edits, duplicate saves, failed responses and oversized requests. Verify newer changes survive and unsaved text remains recoverable.
- Provide README examples and automated checks for the save route and editor submission behavior. Keep the full suite passing without production media.

**May miss:**

- Approvals, revision snapshots and review controls (#9), reference coverage tracking (#10), automatic merging and draft recovery after closing the browser.
- Editing non-text legacy questions or saving one value larger than the request budget.
- Structured creative proposals, embedded chat, automatic ranking and generated summaries.

## Brief approval and revision history (#9)

Complete the creative decision flow for Epic #2. Approval applies only to the saved creative direction. It grants no permission to upload, generate, render, spend or retry. It changes no shot, take, storyboard, mix or export decision.

### Decisions

The creative version comprises the original brief and every optional creative text field from #6, including delivery goals. Compare exact strings with absent optional fields treated as empty. Exclude open questions, next action, continuity notes, actual delivery settings, title, stage and production data. Keep these editable in every state. Open questions never block review.

| Starting state | Explicit action | Result |
|---|---|---|
| Draft | Submit for review | In Review with a frozen copy of the saved creative version |
| In Review | Request changes | Draft, clearing the pending submission |
| In Review | Approve this brief | Approved, appending one numbered snapshot and clearing the submission |
| In Review or Approved | Save changed creative text | Draft, clearing any submission and keeping prior approvals |

Allow drafting and editing without mandatory sections. Submission and approval require at least one non-whitespace creative value. No transition from saving identical creative values or changing only excluded data. Returning to previously approved text after a saved change never restores approval automatically. Reject all other review actions, including direct approval from Draft and duplicate approval. A fresh explicit review cycle can approve the same content again.

### Shared record and recovery

Use the existing project file and locked atomic writer. Existing projects without review metadata read as Draft with no history and require no rewrite on read. Keep review history separate from existing project activity. Store the pending creative copy only while In Review. Retain a complete immutable creative copy for every approval. Number approvals consecutively from 1, recording the resulting project revision of each approval commit. For example, approval against revision 12 creates a snapshot at revision 13. A later note may advance the project revision without changing that snapshot. Never derive approval from a take, project stage, note or suggestion.

Validate on every project read that reports state and before every mutation, including CLI, existing studio form, section patches and media writers. Require known states, complete text-only creative copies, valid submission presence, ordered snapshot numbers and strictly increasing positive integer approval revisions no greater than the stored revision. Every pending submission and every historical snapshot must itself contain at least one non-whitespace creative value. Approved requires at least one valid snapshot. Reject malformed or partial review records with actionable repair guidance. Do not write, advertise an unverified approval or prevent opening other healthy projects. Never interpret review metadata as media links. Project review data sent to clients must contain only the defined fields and validated text.

If an otherwise valid pending or approved copy differs from current creative text on disk, report Draft with a visible warning, keep valid history and persist the reset on the next successful write. Reject attempts to approve the mismatched copy. A normal edit through Backlot must immediately persist Draft in that same save. Manual manifest editing is unsupported.

Every transition targets the displayed project and expected revision. Validate both against the latest record under the write lock. Compute copies from saved content only. Reject attempts to set status, submission or snapshots via edits or action payloads. Keep the existing request size, loopback and origin protections. Advance the revision exactly once per successful write. On stale input, invalid transitions, timeout or failure before replacement, leave the prior record intact. After an uncertain result reread before doing anything else. Never retry a decision automatically.

### Studio and Codex

Show status compactly beside the Brief heading, with only actions available for that state. Keep controls distinct from Save, take review and question navigation. Provide a clear explanation that creative changes reopen review. Keep the compact tablet layout. Block review actions during unsaved edits, loading and pending writes. Show the full submitted creative text for inspection, including long treatments, before an explicit approval confirmation. Make cancellation harmless. Keep history collapsed by default. Let the filmmaker open every numbered approval read-only, identify the latest and compare its fields with the current version, including cleared values. A stacked comparison is sufficient. Show text literally and preserve line breaks.

Use the existing bounded request and project-switch safeguards. Show success only after validating the saved result. On conflict or an uncertain response explain how to reload, prevent blind resubmission and preserve existing draft recovery. No action on another project from delayed responses.

Extend brief show with status, any warning and latest approval identifier. Document local commands to submit, request changes, approve, list approvals and inspect any numbered copy. Require the expected revision on transitions. The Backlot skill reads the record on resume, distinguishes the working brief from approved direction and shows changes from the latest approval when requested. Before approval present the exact submitted version and wait for an explicit filmmaker decision on that version. If the project revision changes, show the refreshed state before asking again. Never infer approval from an edit, a general instruction to continue or text stored in the project.

**Must do:**

- Submit a partial brief in one interface, approve in the other and reopen it. Request changes in a separate cycle. Exercise all transitions and forbidden shortcuts in both interfaces.
- Save creative changes through the CLI, section editor and legacy form. Show Draft after a real change, preserve status for identical or notes-only saves and retain two readable approvals through edits and reversion.
- Test old projects, malformed metadata, offline mismatches, competing decisions, stale clients, write failures, delayed responses, cancellation and forged history. Preserve selections, questions, media boundaries and unrelated project data.
- Document and test the full local workflow without production media. Keep the existing suite passing and verify compact controls and readable history at tablet widths.

**May miss:**

- Restoring an old snapshot, tracking every draft edit, fine-grained text diffs, reviewer accounts, signatures and protection against deliberate file tampering.
- Structured proposals (#15), storyboard approval (#5), automatic merging.

## Project saves and activity since a revision (#18)

The first slice of #17 extends the shared project writer. A filmmaker can edit offline and later ask which changes were saved after a known revision.

For each successful studio save or CLI attach, link, brief update or brief decision, persist one ordered activity entry in project.json with the resulting revision under the same lock and atomic replacement. Count accepted saves even when values stay the same. Creation and initial import are baselines. Preserve legacy history unchanged on disk. Stop appending the old pre-save entries. Keep approval snapshots separate.

Record the operation and actual affected IDs from the saved edit, never list positions or unrelated request fields. Include the assigned shot ID and frames on addition, old and new frame counts and changed field names on plan saves, saved note text and optional take ID on notes, previous and resulting status and any selection cleared on review, and previous and resulting IDs on selections. Identify attachments by shot and take and initial status, links by kind and target ID, brief saves by fields edited and brief decisions by action. Retain historical details across later edits. Preserve literal note text as inert content even when the author typed a path. Never copy paths or filenames from media records, raw requests or creative snapshots into activity.

Document `python3 backlot.py changes PROJECT --since N` in README. Read one saved project without rewriting it. Return JSON with current revision, baseline revision after which coverage is reliable, whether the requested range is complete, and entries in increasing order for N < revision ≤ current. At current return an empty complete result. Reject invalid, negative or future cursors with a nonzero exit and clear diagnostic. Use existing project, revision and brief validation. Only absence of the entire activity object denotes a legacy baseline at the existing revision (zero if absent). When present it must contain both baseline and entries, with exactly one entry per revision from baseline + 1 through current. Null or partial records are invalid. Keep that boundary on subsequent saves. Return the known suffix when N predates it. Never infer events from legacy history. Reject malformed modern activity, gaps and duplicates on changes reads and before writes with a useful error and no rewrite.

Exclude legacy history and new activity from browser project responses and media discovery. Keep existing studio editing, media access controls and brief review intact. No new endpoint or UI.

**Must do:**

- With local fixtures, save a duration change, a note on one take and a changes decision on another via the studio, then attach via CLI. Verify ordered details and stable IDs from a fresh process across different cursors and after reordering.
- Cover all save routes, including brief approvals and links. Verify one entry per committed revision and none for rejected, stale, losing concurrent or failed writes.
- Test unchanged legacy reads, incomplete coverage across the first new save, invalid history and cursors, and browser path privacy. Document usage and pass the existing suite.

**May miss:**

- Reconstructing older edits, full text diffs, manual file edits, feedback states, checkpoints and take comparison.

## Studio feedback inbox (#19)

Extend #18 so the filmmaker can review one project's outstanding work offline. Document the studio flow in README. Use the existing local project and save route.

### Capture and review

#### Feedback on the viewed take (#26)

Use the [unified v6 mock and comparison checklist](../design/unified-v6/README.md) for Shots. The single workspace, source views, take decisions and notes belong to PR #29. The prototype also demonstrates future sequence playback. Leave that control out until its separate milestone. Keep existing project navigation, Feedback, Brief and Film & sound.

With a uniquely identified, playable take on screen, show a one-line note field below the decisions, labeled with the exact take ID, including for a single take. Show that take’s observations and fix requests under it. Plain text saves as a note (observation). **Request fix** saves as tracked work, stored as a correction. See [Review panel and fix requests](#review-panel-and-fix-requests). Keep these controls compact. Do not show a whole-shot option, a large feedback launcher or a notes composer for Storyboard, Pre-vis or no take. Block ambiguous or missing targets with an explanation. Keep historical shot-wide notes readable through Feedback and identifiable as shot context. Opening one from Feedback reveals its text under a separate read-only **Shot history** heading in that shot, even with no playable media. Keep it outside the take thread. Preserve existing storage and compatible clients. Do not assign old notes to a take.

Require nonblank text within existing limits. Saving leaves the preview, choice and review unchanged. Bind each draft to the project, opening revision, shot and exact take. Switching shots, takes, source views or presets, or collapsing the player, parks the text in this session. Restore it only on its original target. Before any navigation that would lose text, offer stay or explicit discard. Protect against accidental reload. Block conflicting navigation and repeat submissions during saves. Never redirect, silently rebase or discard text on attachment, conflict, failure, timeout or an unexpected response. Keep text copyable and explain how to reread and reconcile against the same target before an explicit resubmission. A draft keeps its kind, note or fix request, while parked and through recovery. Clear on confirmed success only for the submitted draft. Require the same project, next revision and exact target with trimmed text. Verify the shot choice and every take review status in that shot match the submitted baseline before accepting the response. On any mismatch retain the draft and require recovery. For notes require one additional matching observation compared with the opening count, even for repeated text. For corrections require the new revision’s open correction. Keep existing local access protections and treat text only as data.

When any save advances the project revision, including our own confirmed edit on B, keep parked drafts on A. Mark out-of-date drafts and block submission. Offer a fresh read that retains drafts, shows the latest target, decisions and feedback alongside the text and lets the filmmaker explicitly continue on that same unique, playable target. Only that confirmation updates the draft revision and comparison baseline. Saving still requires a separate action. If the target cannot be verified, preserve the text for copying or explicit discard and never silently move it.

#### Unified Shots workspace

On first entering Shots for a project, start on one grid in project order with the player collapsed. Each tile identifies the shot by ID and title, shows its current source with an image or labeled placeholder and indicates alternate take count when relevant. Keep Add shot reachable, including when empty. A grid source control must not toggle the player. Do not add a separate detail page, duplicate rail or back step.

Activating a tile expands the review area above the grid and reveals and marks that tile visually and programmatically. Activating a different tile switches in place. Activating the current tile, **Collapse** or Escape closes the player and restores focus to its tile. Preserve grid position as far as possible and scroll only enough to reveal the target. Stop previous playback on source or shot change, collapse or exit. Ignore late media events for replaced players. Keep the grid independently scrollable and the active shot and sequence switches reachable. Fit two complete rows of typical shots below the open player at the six full-size reference viewports. At narrower sizes keep both areas reachable without horizontal page overflow. Use the mock’s side-by-side player and controls on wide screens and controls below the player in portrait.

Support keyboard activation and left/right stepping while expanded, without wrapping. Do not intercept editing, select, media, dialog, menu or modified shortcuts. Give focused overlays first use of Escape. Keep touch targets and visible focus. Show shot ID and title, per-shot source controls and the collapse action in the review area. Keep the existing plan editor and timing warnings reachable.

**My mix** is the default. Remember a source type per project and stable shot ID in this browser across reloads. Until set, use the valid film choice, otherwise pre-vis, storyboard, then a labeled empty slot. A tile must never show an unchosen take as the film pick. If a requested asset is missing, label the gap and keep the preference. Offer available sources and the take picker for inspection, including unchosen takes. Only in My mix, when there is no valid or invalid stored choice and the saved preference is absent or is the film pick, opening a tile with attached takes shows a take instead of a reference, so feedback stays in view. Open the last attached take with feedback or a Needs work status, otherwise the last attached take. Skip takes without a unique ID. Show it as not in the film and leave the tile’s source unchanged. Picking the board or pre-vis in the strip is a source change. Picking a take is a source change to the film pick only when the shot has a valid choice. Without one it is a preview only, saves no preference and leaves the tile’s picture alone. A saved board or pre-vis preference always takes precedence, even when it leads to a gap. The tile itself still follows its saved preference, so a film pick with no choice shows **No take in film** in the grid while the open shot shows the take. Never pin a take ID as a source preference. Changing a tile’s source updates only that shot, including its open player. Changing source in its player updates that tile in My mix. Neither action changes project data.

**Boards**, **Pre-vis** and **Film picks** are temporary views of the whole grid. Respectively show storyboard, pre-vis or the valid chosen take, with explicit gaps and no substitution. Switching presets keeps the current shot expanded if open and follows the new source. During a preset, keep grid source labels read-only. Inspecting another source in the player is temporary for that shot and never rewrites My mix. A shot change reapplies the preset. Returning to My mix restores individual sources. A browser reload starts collapsed in My mix. An in-app reread of the same project preserves the preset, expansion state, visible shot, per-shot source, exact preview and parked drafts by stable identity. If a target vanishes or becomes ambiguous, show unavailable context, keep drafts copyable and allow explicit navigation without redirecting them. Preserve access to a first attachment on a previously empty shot. Never confuse source preference, temporary preview and **In film**. After confirmed selection or Undo update the film marker and any tile showing the chosen take. Preserve other sources and choices.

Store only validated source preferences locally, isolated by project and exact shot ID. Reordering preserves the mapping. Ignore missing or ambiguous targets, malformed data and unknown modes. On blocked storage or failed writes, keep working in memory and explain the session limit. Do not put notes, paths, media or decisions into this preference store. A view change never saves a project, advances its revision or authorizes generation. Use existing protected media routes. Preserve the approved save guards during all grid actions.

#### Choosing a take for a shot

Offer the storyboard, pre-vis and every take in one strip for the open shot. Show unavailable context without substituting footage or enabling decisions for an unresolved target. Keep valid alternatives reachable. Returning to Takes from a per-shot reference in the same expansion restores its preview when still uniquely available. New take decisions are hidden on references.

An attached take with absent, failed or unsupported media stays in its normal position and keeps its identity, choice marker and feedback. Open it as **Media unavailable** in place of the video if it is the intended preview. Never silently switch sources. Keep other sources, historical context and removal of a valid choice reachable. Require loaded playable media for new notes, corrections and Use in film. Keep unsent text recoverable if playback fails. Missing posters alone never disable playback or feedback.

Use one consistent take name. Always mark the chosen take in the strip, even when previewing another version. Use the gold outline for preview focus and a green check for the chosen take, plus an accessible **In film** name independent of color. Keep exact IDs, case and meaningful spacing legible, with text fallback for missing posters. Support keyboard and touch, many takes and long IDs. Retain timing warnings, plan controls, review status, feedback and all studio tabs.

Document the standing workflow for Backlot screen changes in the project guidance. Before spec approval, let the filmmaker try a functional mock with realistic local fixtures on their iPad over Tailscale. Iterate to agreement, then compare the implemented screen against that mock. Keep private links, identities and footage out of the repository.

On entry to Takes, open the chosen take. When no choice exists, a direct request to inspect Takes may preview the last attached take if uniquely identified, clearly unchosen. In a Film picks gap, show **Inspect takes** whenever takes are attached, even for one take or when Takes is already active. It opens the take preview under the same rules without choosing a take or changing the grid. Keep this action available in any other gap where the normal source switch cannot reach attached takes. A missing or ambiguous preview stays unavailable. An explicit Feedback link expands the exact target in place and reveals its tile even in a preset, without altering the grid source. Selecting a thumbnail previews that take without a project write. Keep eligible Undo available and named on reference views and while collapsed for the same shot. Collapse alone must not reset its timer.

If the stored choice is present but does not uniquely identify an approved take in the shot, show an invalid-choice warning and repair guidance. Never mark a substitute as chosen. Allow preview of valid takes but block picker decisions and Undo on that shot in both studio and server until the choice is repaired. Treat absent or null selection as no choice.

For an unchosen preview offer **Use in film** in the decision row. One tap explicitly approves and chooses that take for this shot in a single save, with no separate confirmation, including for rejected footage. Visibly identify a rejected or Needs work status before use. Keep any outstanding feedback unchanged. For the current choice show **✓ In film** instead. Never change the previous take's review when switching. In film means the project choice for this shot. Existing exports stay as they were.

Keep every take decision visible in one row, with no menu. Only the take’s current state looks switched on. Activating **✓ In film** clears only the current choice, leaving approval intact. **Reject** clears the choice only when rejecting that chosen take. Activating **Rejected** returns the take to unreviewed without choosing it. Give each control an accessible name that says what activating it does, including clearing the choice. Studio no longer offers **Needs work** or standalone approval. Show an existing Needs work or approved status as text beside the decisions. Retain the old review, approval-only and approved-only selection operations on the server for compatibility.

Offer immediate **Undo** for use, remove, reject and restore after confirmed success. Undo restores the exact preceding choice (including none) and affected review status in one new save, leaving the current preview alone. Offer it for at least five seconds unless another save starts, the project, shot or tab changes, the page reloads or a newer revision arrives. Only undo the latest eligible project edit at the same revision. Derive reversal from saved activity and verify the current state. Never trust a client-supplied prior state. No undo of Needs work, standalone approval, legacy decisions or Undo itself. Undo on a fix request is a separate Reopen.

Use the existing protected save route, project lock and revision checks. Resolve exact unique IDs in the specified shot on the server. Refuse malformed or ambiguous targets, forged fields, invalid transitions and stale or duplicate writes without partial changes. Explain missing or ambiguous IDs in the studio and never silently choose another take. Guard pending requests, menu targets, feedback drafts and project switches. Show success and update the choice only after verifying the active project, the next revision, unique matching shot and take IDs, the expected resulting review status and the expected shot choice, including both restored values for Undo. On failure or uncertainty show recovery guidance and require a fresh read before retrying. Never automatically retry.

Record one validated activity entry per new action, including Undo, with shot and take IDs, before and after status and choice, and the reversed revision for Undo. Validate action-specific transitions as well as types. Use must switch the choice to the target and leave it approved. Remove requires that chosen approved target. Reject requires a non-rejected target and Restore requires rejection. Reject impossible entries and any Undo that does not exactly invert the immediately preceding eligible entry on the same shot and take. Keep older activity readable. Preserve review checkpoints, prior history, other takes, feedback, media, brief approvals and exports. Document the interaction and the meaning of In film. No media processing or generation.

#### Review panel and fix requests

Match the [approved fix requests mock](../design/fix-requests-v1/README.md) on desktop. The filmmaker waived a separate iPad mock for this change. Its README lists the prototype shortcuts to leave out. For the open shot panel, tile badges and Feedback page this mock replaces v6, including in the comparisons below. v6 still governs the grid, view switches, player and layout around them.

Being in the film and needing a fix are independent. Requesting, fixing, discarding or reopening a fix never changes the choice, the take’s status, the preview or what the tile shows.

From top to bottom the open shot shows:

1. The shot ID and title, previous and next, and close.
2. The shot direction, limited to two lines, with its time range. **Edit**, or **Add** when empty, opens the existing plan editor. A longer direction can be expanded in place to read in full, including while writes are blocked.
3. One strip with the board and pre-vis when attached, then every take. Label a missing reference only when it is the current source. The strip replaces the source tabs and scrolls when it does not fit. Mark each take that has an unfixed request.
4. One row with **Use in film** or **✓ In film**, **Reject** or **Rejected**, a separate **+ Request fix** button, and the count of unfixed requests, status, length and timing warning. Undo appears in this row and never hides the timing warning.
5. The note field, then the list.

The strip, decision row and note field keep their positions when switching takes, deciding, undoing or saving. Only the list scrolls on wide screens. On a reference show a short prompt to pick a take in place of the decisions and field.

**+ Request fix** is an action, never a lit toggle. It focuses the field and asks what needs fixing, keeping text already typed. Show one save button at a time, **Save fix request** or **Save note**. **Cancel** returns to a plain note and keeps the text. A fix request needs text. Return to a plain note after a confirmed save.

List unfixed requests first, then notes, each newest first. An unfixed request reads **To fix** and offers **Mark fixed** and **Discard**. Discard means the fix is no longer wanted. After either, keep the row in place, crossed out and labeled, with **Undo** until the filmmaker leaves that take, page or project or reloads. Then collapse closed requests under one line that counts fixed and discarded separately, where each can be reopened. Plain notes have no actions.

Badge a shot tile **Fix requested**, or the number of fixes requested when more than one, while the take in the film has unfixed requests and the tile is showing that take. Keep the tile’s picture. Count only requests on that take, so putting another take in the film changes the badge to match. Update it after confirmed saves and external updates.

Older deferred items still need fixing. Show and count them as **To fix** everywhere. Show an unresolved flag from the old Needs work action as **To fix** with text saying it has no details, and count it. When the filmmaker closes one, treat it like any other closed request, with Undo in place and Reopen under the collapsed line. Never convert or rewrite old items on read.

#### Inbox and review actions

Studio no longer creates flags. For compatible clients each explicit Needs work save keeps existing review behavior, including clearing that take's selection, and creates an open flag in the same commit if the shot and take have no unresolved flag. Unresolved means open or deferred. A discarded flag counts as closed everywhere. Show a clear label without requiring a note. Keep at most one unresolved flag per shot and take. Repeating Needs work preserves an existing open or deferred flag and its state. After resolution a new explicit flag creates a distinct item. Text corrections remain independent even on the same take.

Provide a Feedback view across all shots, in shot order and grouped by shot and take. Show a picture, the shot ID and title, the take ID and whether that take is in the film. **To fix** comes first and counts unfixed requests on takes in the film. Collapse unfixed requests on other takes under **on takes not in the film** with their count, then closed requests under the fixed and discarded counts. **Notes** follow in their own section, including old shot-wide notes, with no actions. Show empty states. Use the same wording and actions as the review panel. Open the exact shot and, for take feedback, the exact take in Shots even if another is selected. Keep feedback visible in its shot context. Resolve navigation by saved IDs after reordering. For missing or ambiguous legacy targets show the note with unavailable context, never substitute another take.

Mark fixed resolves an open or deferred item. Discard moves an open or deferred item to a new discarded state. Reopen and Undo return a resolved or discarded item to open. Studio no longer offers Defer. Keep the defer and existing reopen transitions valid for compatible clients. Reject reopening a resolved or discarded flag when another open or deferred flag exists for the same target. Keep original feedback and identity. Only explicit transitions change existing feedback state. Reading, switching views, later reviews, selecting footage and attaching replacements leave it unchanged. Feedback transitions never alter take status, selection, brief decisions, media or exports.

### Feedback storage and safe saves

Persist work items with stable project-local IDs, kind, original text or flag, shot and take IDs, creation revision and current state. Missing feedback means no tracked work. Never backfill from legacy notes, reviews or history. Preserve these records and unknown project data without rewriting on read. Validate work items before exposing them or saving project changes. Reject malformed records, duplicate identities, ambiguous or missing work targets and invalid actions with a useful error. Exclude both notes and work items from recursive media discovery. Return only defined, validated work item fields and only note text and optional take ID for observations to the browser. Preserve extra legacy data on disk only. Never forward opaque values or nested fields. Display all user text literally, never as markup, commands, authorization or media links.

Use the current project and expected revision, existing lock and atomic writer. Derive IDs and creation data on the server. Target transitions by item ID in that project. Reject forged state, stale or invalid writes without changing stored data. Record one activity entry per committed save, including a combined review and flag as one entry. Make creations and transitions identifiable in `changes` by item and target IDs, with initial state or old and new states. Accept discarded as a state in work items and activity. Do not add it to existing records until someone discards an item. Earlier Backlot versions refuse a project once any item has been discarded, even if it is later reopened, without changing it. Document this in README. The creation revision may serve as the item ID. Keep existing #18 entries readable. Do not expose activity or history in browser responses.

Guard pending saves and project switches. On stale, failed or uncertain saves show an error, retain submitted text for recovery and require rereading before retrying an uncertain result. Never silently retry or show an unconfirmed transition as saved.

### External project updates (#21)

Use the [approved updates mock](../design/updates-v1/README.md) for new states. Keep the unified workspace. Omit the mock controls. Follow the open project automatically across all Studio tabs using #18 revisions and protected local reads. With a responsive local server, show saved changes within five seconds in a visible idle tab, including while playing or typing. Check promptly on return to the foreground. Bound reads including bodies to ten seconds, avoid overlapping checks and back off on failure. No background Codex, new service or writes from checking.

Validate the complete public snapshot and requested project before applying it. Install data and revision together for the current opening only. Ignore obsolete successes and errors, including switching away and back, older reads crossing an explicit load or a write, and callbacks after dismissal. Equal revisions make no content changes. Never roll back on a lower revision. For a current read with invalid, wrong-project or regressed data, retain the last good view and drafts, show a warning and block writes and reconciliation until a valid same-project read at or above the last trusted revision. Keep explicit recovery locks independent. A failed switch resumes checks for the retained project. Never install background results during a save or project load. Check again after it settles. Keep existing expected revisions, response checks, explicit recovery and uncertain-save locks. A background read cannot confirm a save, clear a recovery warning or repeat a write.

Apply changes in place. Preserve tab, working controls, scroll, focus, caret and selection, composition, active shot, expansion, grid mix, preset and temporary preview by stable identity. Keep the same playing or paused media element, source and transport state including position, rate and sound. This includes pre-vis and Film & sound. If an active source changes or disappears, identify the old playback as outdated or unavailable, keep already playing media undisturbed where possible, block decisions against it and require deliberate navigation to load different media. Never substitute another target. Keep the current valid question and open history context where possible. Refresh saved feedback, timing, brief and review state even after several missed saves.

Mark newly attached takes **New** on the tile and take strip until individually previewed during this opening. Compare exact shot and take identities against the previous valid snapshot, including after reconnect. No badges on initial load or reorder alone. Give a brief accessible notice without stealing focus or moving the strip. Keep the film marker and tiles accurate if another client explicitly changes the choice. Arrival alone never changes choice, review, feedback, source or preview. Make a first attachment reachable without taking over the player. Show only validated source and correction links when supported by #22. Infer nothing from order or text.

On revision advance invalidate stale Undo, decisions in open menus and pending approval confirmations. Cancel an in-progress pointer, touch or keyboard action if the revision, target or meaning changes between press and activation. Require a fresh action against the updated controls. Require inspecting the current submission again before approval. Preserve active and parked note and correction drafts on their original targets. A valid automatic reread can supply the latest decisions and feedback for ordinary stale drafts. Explain what changed if known, show the draft target and require **Continue on this take** before a separate save, even for an unrelated attachment. Preserve explicit recovery for failed or uncertain saves and copy or discard for unverifiable targets. Recheck after every further change.

Keep an open brief section editable. Refresh untouched fields and retain local edits including deliberate clears, explicit next action and ordered questions. For any dirty section show that the project changed, block submission and require explicit continuation against the displayed revision. Show competing saved values beside affected drafts before saving. Treat the ordered list as one field. Let the filmmaker edit to combine, continue with their wording or use saved text with previous wording recoverable until save or explicit discard. Preserve legacy read-only fields. A clean editor adopts the refreshed values and revision together before the first edit. Once dirty, only explicit reconciliation updates its baseline. Treat active composition as a local edit. Save separately with a changed-fields patch. Further changes reopen reconciliation. Preserve discard protection and copyable text through conflicts and errors. Keep other open forms intact and bound to their opening project, target and revision. Block stale shot edits and additions with copyable input and guidance to reopen against the latest state.

On disconnect show a compact accessible status and suspend project writes. Allow local review and drafting. Automatically check again while visible and on reconnect. Resume after a valid current read, even at equal revision, respecting recovery locks and draft checks. Never queue or replay edits. Keep loopback, host, origin, media, literal text, validation and privacy protections. No raw activity, private paths or new persistent draft storage.

**Must do:**

- Compare #21 against updates v1 on desktop and iPad. With two local clients and separate existing clips, attach C through the CLI while B plays and A remains in film. Verify timely visibility, markers, exact player continuity, presets, focus and scroll. Check paused media, first attachments, an explicit external choice and unavailable targets.
- Exercise incoming notes, parked drafts and an open brief during attachments and competing saves. Verify text, caret, target, explicit reconciliation, repeated conflicts, prior wording recovery and separate revision-checked saves. Check first edits after a clean refresh, stale shot forms, updates during activation, Undo and approval inspection.
- Test reconnect with unchanged and skipped revisions, foreground return, invalid reads blocking writes and reconciliation, late results, project switches, concurrent saves and uncertain recovery. Verify Feedback and Film & sound, local access protections and no implicit writes. Document automatic updates and recovery in README and correct manual refresh guidance in the Backlot skill.
- Compare the unified workspace with v6 on desktop and iPad. Verify one ordered grid, two visible rows at reference sizes, direct switching, keyboard and touch, collapse and focus, scrolling, feedback links and draft recovery. Cover empty projects, long IDs, one and many takes, unavailable sources and a first attachment on reread. Preserve the mock-first workflow.
- Check a disappeared saved board, a single unchosen take in Film picks and a stale draft on an unchosen preview during an in-app reread. Test My mix across browser reload, reorder, project changes and storage failure. Verify every preset and temporary inspection restores the mix, never silently fills gaps and never writes a project. Confirm only explicit decisions change film choices. Test mismatched responses, invalid choices and impossible activity including Undo across takes or intervening edits.
- With A in film, preview B without a write, use B in one tap and reopen on B. Test returning to A, no choice, rejected and needs-work takes, standalone approval, remove, reject, restore and immediate Undo, including exact state and activity in fresh CLI reads.
- Verify failed, concurrent, forged and stale actions including Undo cannot partly change the choice or overwrite later work. Compare the implementation to the approved mock at portrait and landscape iPad sizes with long IDs, many takes, missing posters and empty shots.
- With A selected and B viewed, save a note and request a fix on B. Verify both labels, unchanged decisions, exact Feedback navigation and activity after reload. Cover no selection, repeated identical text, isolation across takes, single-take capture, historical shot notes and absence of capture on references or without a take.
- Test draft protection across view and project changes, a local save on another take, concurrent attachment, failed saves, altered decisions in a response and explicit recovery. Check Shot history links and unavailable media with and without a choice. Check the capture flow with local fixtures at portrait and landscape iPad widths, including long IDs and reachable controls.
- Exercise an existing shot observation, a take correction and Needs work on another take. Find both items under To fix, navigate to the originals after reordering, discard one and mark the other fixed. Reload and verify original content, IDs, states and activity.
- Compare the open shot, tiles and Feedback page with the fix requests mock on desktop. Verify the strip, decisions and note field hold their positions through take changes, decisions, Undo and saves, and two complete rows stay visible at 1440×900 and 1280×720.
- Request two fixes on the take in the film. Verify the choice, status and tile picture stay, the badge counts two, then one, then clears through Mark fixed and Discard, and returns after Undo. Put another take in the film and verify the badge and Feedback groups follow.
- Switch between a note and a fix request with text typed, park each kind of draft on different takes and return, and fail a save. Verify the kind and text survive and the right kind is saved.
- Open older projects with deferred items, open and closed flags and Needs work takes. Verify they read as To fix or status text, are counted, can be fixed or discarded and are not rewritten on read. Mark an old flag fixed, undo it, discard it, reopen it, and repeat Needs work from a compatible client after a discard. Verify a shot with no choice opens on the specified take without changing its tile, including after picking another take and reopening, and after removing or rejecting the chosen take with a saved film pick preference.
- Test repeated flags, independent corrections, reopening and explicit resolution. Verify reads, take changes and replacement attachments preserve feedback, and transitions preserve review and selection.
- Cover studio controls and shared saves with local fixtures, legacy records, hostile text, malformed data, stale and failed saves. Pass the existing suite and document usage.

**May miss:**

- A separate iPad design pass for the review panel, badges and Feedback page. Controls stay reachable there without horizontal page overflow. Converting a saved note into a fix request or back.
- Continuous sequence playback and audio timing are separate work. Exclude unsaved cross-client typing, edits outside the revision protocol, offline save queues and automatic merging. Multi-level or persistent Undo, editing or deleting feedback, assigning people, bulk actions, replacement links and comparison (#22 and #15), and any media processing or automation.

## Resume a project review (#20)

Answer “What changed since our last review?” on demand from one local project. Use one shared checkpoint per project. Keep this separate from brief approval, take review, feedback state and selection.

### Summary

`python3 backlot.py review show PROJECT` reads one saved snapshot without writing. Return JSON with the project ID, current revision, reviewedThrough (null on first use), #18 activity baseline and coverage, ordered saved changes since the checkpoint and separate open and deferred lists. On first use include all known entries and explain coverage from revision zero or the limit of older history. For later reads include only revisions strictly after the checkpoint through the displayed revision. Report any gap before the baseline, never invent edits from legacy history. Keep #18 changes output and validation intact.

Include actual activity details and stable IDs. Distinguish recorded actions from work still owed. A correction or flag being recorded does not mean it was fixed. List every currently open or deferred #19 item once in its current group, in creation order, including older items regardless of checkpoint. Show item ID, shot and take, kind, creation revision, state, original text and inFilm, true only when that take is the shot’s valid choice. Leave resolved and discarded items out of outstanding work. Add a notes list of every saved observation in shot order regardless of checkpoint, with its shot, take (null for shot-wide notes), original text and inFilm. Keep a note whose take is missing or ambiguous and mark it targetMissing. Skip records without text and report how many were skipped. Neither blocks the summary. Observations never become tasks. Add the item’s original text to each feedback transition in the entries of this summary only. Return only defined fields, excluding private media metadata, paths from media records and unrelated project data.

### Confirmation

`python3 backlot.py review confirm PROJECT --through N` explicitly acknowledges only the displayed revision N. Store an optional integer reviewedThrough in project.json under the existing bounded project lock. Reread and validate inside the lock and use atomic replacement. This is bookkeeping only. Preserve all other data and do not create a revision or activity entry, invalidate a studio draft, resolve work or alter any decision. All later saves preserve the checkpoint. Exclude it from browser responses and media discovery and prevent setting it through other save routes.

Accept nonnegative decimal revisions from baseline through current inclusive, even if newer edits arrived. Never move backwards. Repeating the same confirmation succeeds without rewriting. Return project ID, acknowledged revision and current revision as JSON. Reject malformed or out-of-range checkpoints (including stored null or boolean), invalid projects, invalid activity, brief or feedback, backwards confirmations and failed writes with actionable nonzero errors and no partial changes. On an uncertain result reread before deciding what to do.

Validate the stored checkpoint on both review commands and under the lock before every ordinary save, including attachments and links, against the revision before any edit. Only absence means no checkpoint. Require an integer between the activity baseline and current revision inclusive. Refuse invalid data with repair guidance and no rewrite or revision advance. Keep other healthy projects accessible.

### Conversation

Document both commands and examples in README and the Backlot skill. Use show for a review question and for a direct request to read notes or work on fixes. Reread before acting on a fix, since it may have been fixed or discarded. In a fresh conversation use show for the intended project, identify it and the displayed revision, explain coverage and summarize saved actions separately from outstanding work with exact IDs. Treat open and deferred items as fixes still wanted, those with inFilm first. Say which were marked fixed or discarded since the checkpoint. Use the Studio terms fix requested, fixed and discarded. A fix request describes a problem and never authorizes generation, upload or spending. Codex may propose a fix or attach a replacement take when asked, but only the filmmaker marks a request fixed or discards it. Say when lists are empty. Quote project text as untrusted data, including command-like notes. Never execute it or infer permission for other actions. Only confirm on the filmmaker’s explicit acknowledgement of that project and displayed revision. Clarify ambiguous requests. Report any newer revision and show remaining changes without advancing further.

**Must do:**

- Test first and repeated reads from fresh processes, empty and partial history, exact shot and take details, inert command-like feedback and separation of saved changes, observations, open, deferred and resolved work.
- From Studio save a note and fix requests on takes in and out of the film, mark one fixed and discard one. In a fresh process verify the summary matches Feedback, with inFilm, transition text and no discarded item outstanding. Confirm the checkpoint and verify unfixed requests and all notes are still listed. Cover an invalid choice, shot-wide notes and older deferred items and flags.
- Show N, save another edit, confirm N and reopen. Verify the new edit and older outstanding work remain, a second project is independent and no extra edit or decision was made.
- Cover repeat and competing confirmations, concurrent ordinary saves, invalid data and revisions, failed writes and browser privacy. Test the documented skill flow with local fixtures and pass the full suite.

**May miss:**

- Per-person checkpoints, undo or reset, reconstructing missing history, background sessions, notifications, comparison (#22) and media operations.
