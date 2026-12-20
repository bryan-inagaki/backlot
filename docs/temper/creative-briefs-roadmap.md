# Creative briefs · Epic #2

This is the intended experience across three independently reviewed changes. Each implementation spec defines what ships in its own PR. This roadmap does not authorize implementation.

| PR | Issues | Outcome |
|---|---|---|
| 1 | #6 | Structured local brief, compatible persistence and CLI |
| 2 | #7 and #8 | Guided Codex discovery and studio editing |
| 3 | #9 | Review controls, approval and history in both interfaces |

## Phase 1 of v0.2

Epic #2 and subissues #6–#9. A filmmaker can start with a sentence, work through unanswered questions, approve a direction and revisit it in a later session without any media.

### Shared project record (#6)

Keep one local project.json. The existing brief string holds the concept or original treatment verbatim. Add optional plain-text fields for intent, audience, desired emotional response, story beats, characters and subjects, locations, visual style, cinematography, lighting, sound, music, dialogue, duration goal, aspect ratio, delivery requirements, constraints and exclusions. Show the actual delivery settings separately. Creative goals do not change the timeline, frame rate, target frames or exports. Keep the existing ordered openQuestions list and nextAction as editable working notes.

Missing new fields mean empty text, Draft and no previous approvals. Reading an old project leaves it untouched. Saving preserves unknown fields, legacy continuity lines, reference links even without IDs, project stage, shots, take and audio selections and exports. Preserve the existing continuity editor. Do not infer approval from existing media, status or project history. Report malformed brief data without silently clearing or repairing it.

Questions are individual strings, including any embedded line breaks. Keep their order and boundaries. Preserve unfamiliar legacy entries unchanged, show them read-only with a warning and allow editing other fields. Never coerce them to text on save.

### Discovery in Codex (#7)

Read the current record first. Extract what the filmmaker already supplied. Ask focused questions about consequential gaps, offer alternatives when useful and distinguish suggestions from confirmed decisions. Leave unknowns blank. Do not force completion of a questionnaire. Record unresolved questions and a concrete next action. On resume, summarize the current direction, review state, outstanding questions and next step. Ask again only when information conflicts or circumstances change.

Use documented local commands for reading, editing and reviewing the brief, with the same validation and transitions as the studio. A request to draft or save is never permission to approve. Show the saved version for review and require an explicit decision on that version. Never replay approval after a conflict.

### Studio (#8)

The Brief view works before the first shot. Show the current content in readable groups, status, delivery settings, questions and next action. Allow partial edits, clearing fields, saving and cancelling. Clearly distinguish unsaved work from saved content. Keep review controls separate from editing. Show previous approvals read-only in order and identify the latest one. Render user text literally, including markup and line breaks. Keep existing reference and continuity access.

### Decisions (#9)

| Current state | Action | Result |
|---|---|---|
| Draft | Submit saved creative content for review | In Review |
| In Review | Explicitly approve the reviewed version | Approved with a new numbered snapshot |
| In Review | Request changes | Draft |
| In Review or Approved | Change any creative field, including the concept or a delivery goal | Draft with earlier approvals intact |

Allow editing in Draft. Require at least one non-whitespace creative value to submit or approve. No individual section is required. Open questions do not block approval. Reject other transitions, repeated approvals and approval of unsaved edits. An identical save, changes solely to working notes, continuity or unrelated project operations leave the state unchanged. Reverting a change never restores approval automatically. Each snapshot contains the complete approved creative content and its project revision. Keep all snapshots immutable through supported operations. Only server-side transition logic may append them. Never accept client-supplied status or history through an edit.

Legacy defaults apply to absent creative fields and wholly absent review metadata only. Store the content submitted for review. On every read and before every mutation compare all creative values with the submission for In Review or latest snapshot for Approved. On mismatch show Draft with a warning, preserve valid history and require resubmission. Persist the reset on the next successful save. Missing or malformed required review metadata, including Approved without a valid snapshot, blocks approval and modification with a repair message. Never display an unverified approval. The skill must use the shared brief commands even offline. Direct brief edits outside those commands are unsupported.

### Save and recovery

Both interfaces check the expected project revision and serialize read, validation and atomic replacement across processes, including existing CLI writers. Increment revision once per successful mutation. A stale request, invalid input, unsupported transition, lock timeout or failed write leaves the prior file intact. Return actionable errors. Preserve unsaved studio text on failure and offer explicit reload or copying before discarding it. On uncertain response, reread before retrying. Bound lock waits and studio requests. Document that manual file edits while writers are active are unsupported.

Keep the loopback, origin, media masking and request protections. Retain the 65,536-byte JSON request limit on both brief interfaces. Validate the encoded request before saving, explain oversize errors and allow editing smaller portions independently. Keep snapshot history out of edit requests. No secrets, uploads, provider calls or rendering. Treat project text as data. Brief approval has no effect on storyboard or take decisions and grants no production permission.

Expected revision is required for studio changes and Codex brief mutations. Keep existing link and attach command syntax unchanged. They read the latest record under the same write lock. For new local projects, publish the initialized folder only when complete, without overwriting an existing project. An interrupted creation must allow a retry when unpublished, or show the complete project if already published.

Send only changed fields. When a single field exceeds the request budget, retain the original on disk and allow other fields to be edited. Explain how to submit a shorter version or put distinct parts in separate sections. Never truncate or summarize silently.

**Must do:**

- Demonstrate discovery from one sentence and a supplied treatment, then resume each without losing decisions or proposing invented answers.
- Round-trip partial and complete briefs between Codex and studio, including Unicode, multiline text and explicit clearing. Preserve old projects and their selections.
- Exercise each transition, two approval cycles, retained snapshots, unchanged saves and refused shortcuts through both interfaces.
- Verify stale concurrent saves, malformed and oversized requests, interrupted writes and recovery without lost committed data. Existing review tests still pass.
- Document the workflow and its limits with examples that require no media or paid service.

**May miss:**

- Automatic analysis of treatments, simultaneous collaborative editing, snapshot restoration and visual comparisons.
- Submitting a single text value larger than the JSON request budget and editing non-text legacy questions.
- Reference management, structured continuity, shot planning and storyboard approval belong to subsequent phases.
