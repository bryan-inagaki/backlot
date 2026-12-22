# Backlot

A local workspace for planning films, reviewing takes and recording editorial decisions with Codex. Free to use. Maintenance is best effort.

## Open the review desk

Double-click **Backlot.command** on macOS or run the following from this folder with Python 3.10 or newer.

```sh
python3 backlot.py serve --open
```

Open [Backlot](http://127.0.0.1:4270) while the server is running. Stop it with Control-C in Terminal. The server listens only on this computer. No account, provider key or package installation is needed for review. Importing video takes requires FFmpeg and ffprobe on PATH.

- **Shots** opens a single grid in My mix. Tap a shot to expand its review area above the grid, and tap it again or use the close button to close. My mix remembers each shot’s source in this browser. Boards, Pre-vis and Film picks temporarily show those sources across the grid, with gaps labeled. One strip in the review area holds the board, the pre-vis and every take. Tap a thumbnail to preview it, then tap **Use in film** to approve and choose it in one save. **+ Request fix** tracks something to fix on the take without changing whether it is in the film. A shot with no choice opens on its last take with feedback, otherwise its last take, and its tile stays as it was. Times are minutes, seconds and frames. The end frame is exclusive.
- **Play all** on the Shots page plays every shot in order, using whatever the grid is showing: a take, a pre-vis, or a storyboard held for the shot's planned length. Choose the sound from each take or a saved mix. Nothing is rendered.
- **Film & sound** plays existing files. **Video files** lists every saved film, with the selected one first. **Show in Finder** opens its folder with the file highlighted. Changing a dropdown auditions a version. Select a mix to save the preference. Choose embedded audio to hear the export itself. A separate mix starts at film time zero and plays in step with the picture. The player shows as muted, so use Mix volume. Changes to the shot list never rewrite existing exports.
- **Brief** opens first for projects with no shots. Read the concept, explore open questions and keep the saved next action, references and continuity notes within reach.
- **＋** creates a project. Pick a unique lowercase folder ID. Add shots in order with frame counts, action and camera directions.

## Work with Codex

Open this folder in Codex. Try these prompts with the [project skill](.agents/skills/backlot/SKILL.md).

- `$backlot I have an idea for a film. Walk me through it.`
- `$backlot Resume the night race. Which shots still need references?`
- `$backlot Compare the selected cut with the latest experiments.`

Codex takes you from the idea to a storyboard, a pre-vis, the look and sound, generated shots and the finished film. It stops after each step so you can look at the result in Backlot. Every paid video needs its own price and your yes. The steps are in [Making a film](.agents/skills/backlot/references/making-a-film.md).

Each project lives in `projects/<id>/project.json`. Keep that folder and your source media backed up. The app references files in place. Moving them breaks links. Projects are ignored by Git. Use only trusted manifests. Studio follows saved project revisions automatically while open, including during playback and drafting. New takes are marked until previewed. Drafts stay on their original targets. If another save intervenes, compare the latest saved values and explicitly continue before saving separately. If updates become unavailable, local review and drafting remain available while project writes pause until a valid read succeeds. After an uncertain save, use the explicit reload guidance and verify the result before trying again.

After updating Backlot, stop and reopen the review desk once. An older copy left running cannot save to projects that use newer features.

## Attach existing files

Example commands for a project named night-race with shot 01 already planned follow. Use your own filenames. IDs are unique within each category. Take IDs are unique within a shot.

```sh
python3 backlot.py link night-race reference front ~/Pictures/front.jpg
python3 backlot.py link night-race storyboard 01 ~/Pictures/board.jpg
python3 backlot.py link night-race previs 01 ~/Movies/blocking.mp4
python3 backlot.py link night-race storyboard 01 ~/Pictures/board-v2.jpg --replace
python3 backlot.py attach night-race 01 v1 ~/Movies/opening.mp4
python3 backlot.py link night-race stem music ~/Music/music.wav
python3 backlot.py link night-race mix v1 ~/Music/mix.m4a
python3 backlot.py link night-race film v1 ~/Movies/review.mp4 --mix v1
python3 backlot.py check night-race
python3 -m unittest
```

Use browser-compatible media such as H.264 MP4 and AAC. Attaching a take extracts one JPEG thumbnail. The check looks for missing files, unapproved selections and duration mismatches. It cannot judge continuity or audio sync.

## Summit Point

The included local project links to the existing video-pipeline media. The purple-rear v2 film and its original v2 mix are selected. The v3 whoosh mix is available separately. Both white-rear films remain rejected. The importer reconstructs selections from the cut list. Other takes start unreviewed. It does not reconstruct the chat history.

For a fresh checkout with the original directory structure, run `python3 backlot.py import-summit ~/development/video-pipeline` once. Existing projects are protected from reimport.

The Backlot app does not submit jobs, upload media or render films. Codex uses the separate `fal.mjs` script for paid videos, one approval at a time. It needs Node and a fal key. Editorial approval never authorizes generation. See [AGENTS.md](AGENTS.md) for production rules.

## Save a structured creative brief

The CLI edits local project records with no media processing. Read the current revision before each update. For a new project start with the following commands.

```sh
python3 backlot.py new night-race "Night race"
python3 backlot.py brief show night-race
python3 backlot.py brief update night-race --revision 0 <<'JSON'
{"brief":"A night race","intent":"Build suspense – Spannung","audience":"Race fans"}
JSON
python3 backlot.py brief update night-race --revision 1 <<'JSON'
{"desiredEmotionalResponse":"Anticipation","storyBeats":"Grid\nFlag","charactersAndSubjects":"Driver","locations":"Track","visualStyle":"Noir","cinematography":"Low angles","lighting":"Headlights","sound":"Engine","music":"Sparse","dialogue":"","durationGoal":"45 seconds","aspectRatio":"16:9","deliveryRequirements":"Festival master","constraints":"One location","exclusions":"No crowds","openQuestions":["Which corner?\nCheck the map."],"nextAction":"Review lighting"}
JSON
python3 backlot.py brief update night-race --revision 2 <<'JSON'
{"intent":"","openQuestions":[]}
JSON
python3 backlot.py brief show night-race
```

The editable keys are `brief` (the original concept), `intent`, `audience`, `desiredEmotionalResponse`, `storyBeats`, `charactersAndSubjects`, `locations`, `visualStyle`, `cinematography`, `lighting`, `sound`, `music`, `dialogue`, `durationGoal`, `aspectRatio`, `deliveryRequirements`, `constraints`, `exclusions`, `openQuestions` and `nextAction`. All are text except `openQuestions`, an ordered array of strings. Use an empty string or empty array to clear a value. Omitted keys keep their stored values. Legacy non-text questions are retained and cannot be replaced through this command. The show command reports actual delivery settings separately from creative goals.

Each update returns the new revision. If the revision is stale or the project is busy, reread it and reconcile your edits before submitting again. Each UTF-8 patch must fit within 65,536 bytes including whitespace. Submit smaller patches with successive current revisions when needed. Concurrent manual edits to project.json are unsupported.

## Guided discovery

Start with a single idea, a partially developed brief or a supplied treatment.
Create a project once, then use the current revision from `brief show` for every
save. The Brief tab in the studio is available before the first shot and edits
one section at a time. Save sends only that section's changed values. Cancel
discards local edits. After a failed save, copy the draft and reload the project
before reconciling. Keep each request within 65,536 UTF-8 bytes, including the
JSON envelope in the studio.

The brief leads with your concept and intended feeling. Use **Read full
treatment** when the concept is long. Browse open questions with the arrows
or expand **All questions**; neither action edits the brief. A saved next
action appears beside the questions, with automatic prompts labelled as
suggestions. Each editable section retains a local Edit button. Shots and
Film & sound remain available in the navigation.

**One-line idea.** “An amateur racer drives through the night.” Ask what the
audience should feel and which visible details need to stay consistent. If the
filmmaker chooses suspense and agrees to retain the rear wrap, save those
decisions and keep the missing rear view open.

```sh
python3 backlot.py new night-drive "Night Drive"
python3 backlot.py brief show night-drive
python3 backlot.py brief update night-drive --revision 0 <<'JSON'
{"brief":"An amateur racer drives through the night.","desiredEmotionalResponse":"Suspense","constraints":"Retain the rear wrap.","openQuestions":["What does the rear wrap look like?"],"nextAction":"Gather the rear view."}
JSON
```

**Partial brief.** On resume, summarize suspense, the wrap constraint, the
unanswered rear view and the next action. If the filmmaker supplies a cockpit
constraint but defers the helmet, append the new requirement and unanswered
choice while leaving the earlier direction intact.

```sh
python3 backlot.py brief show night-drive
python3 backlot.py brief update night-drive --revision 1 <<'JSON'
{"constraints":"Retain the rear wrap.\nKeep the cockpit layout consistent.","openQuestions":["What does the rear wrap look like?","Which helmet should the racer wear?"],"nextAction":"Gather rear and cockpit views."}
JSON
```

**Treatment.** For a new treatment, create a separate project and save the
filmmaker's original prose verbatim. Record any agreed story beats separately.
If delivery goals are still undecided, leave them open. A suggested soundtrack
can remain an outstanding question until the filmmaker chooses it.

```sh
python3 backlot.py new tidal "Tidal"
python3 backlot.py brief show tidal
python3 backlot.py brief update tidal --revision 0 <<'JSON'
{"brief":"A fisher waits on the shore.\nThe tide rises as the last boat returns.","storyBeats":"Waiting\nReturn","openQuestions":["Music or natural sound?","What duration is intended?"],"nextAction":"Discuss sound and duration."}
JSON
```

These examples use the revisions produced by the preceding commands. For
existing projects always reread the saved brief and reconcile conflicting
changes before submitting a new revision. A saved draft records creative
direction without production approval.

## Review a saved creative brief

The Brief tab shows Draft, In Review or Approved. Submit saved creative text for
review, then inspect the complete submitted version before choosing **Approve this
brief**. Open questions can remain unanswered. **Request changes** returns the
brief to Draft. Creative edits reopen review, while editing working notes keeps the
current review state. Expand **Approval history** to read and compare each
numbered approved version with the current direction.

These local commands work with the same saved review record as the studio.
Use the current revision shown by each read, and read again after each decision.

```sh
python3 backlot.py brief show night-drive
python3 backlot.py brief submit night-drive --revision 2
python3 backlot.py brief show night-drive
python3 backlot.py brief approve night-drive --revision 3
python3 backlot.py brief approvals night-drive
python3 backlot.py brief inspect night-drive 1
```

For a separate review cycle, submit again from Draft, then use
`python3 backlot.py brief request-changes night-drive --revision N` with the
current In Review revision. If the revision has changed or the result is
uncertain, reread before taking any further decision. Approval applies only to
creative direction and grants no permission for generation, uploads, rendering,
spending or retries.

## Read saved project changes

Use the revision from the last saved project you reviewed.

```sh
python3 backlot.py changes night-race --since 4
```

The JSON reports the current `revision`, the coverage `baseline`, whether
the requested range is `complete`, and ordered `entries` for revisions after
the cursor. If the cursor is the current revision, the entries are empty and
coverage is complete. Projects created or imported before activity tracking
have a baseline at their first tracked save's preceding revision. Earlier
cursors return the known suffix with `complete: false`. Negative, invalid and
future revisions fail with a diagnostic.

The command reads the saved project without modifying it. Each accepted studio
or CLI save records an operation and its affected IDs or edited field names,
including unchanged saves. Approval snapshots are available through
`brief approvals` and `brief inspect`.

### Feedback inbox

In Shots, preview a take and write in the field below the decisions.
**Save note** records an observation. **+ Request fix** asks what needs fixing
and **Save fix request** tracks it on that take. **Cancel** turns it back into a
plain note and keeps your text. Drafts stay with their original take, as a note
or a fix request, while you inspect other sources.

Being in the film and needing a fix are independent. Requesting, fixing,
discarding or reopening a fix never changes the choice, the take's status or
what the tile shows. While the take in the film has unfixed requests, its tile
reads **Fix requested** or the number of fixes requested. The strip marks every
take that has one.

**Mark fixed** closes a request that has been dealt with. **Discard** closes one
you no longer want. Either stays in place with **Undo** until you leave that
take, page or project or reload. Closed requests then collapse under one line
that counts fixed and discarded separately, where each can be reopened.

Open **Feedback** for the whole film. **To fix** lists requests on takes in the
film first, then requests on other takes and closed requests under collapsed
lines. **Notes** follow, including older shot-wide notes. Select the picture or
shot name to open that shot and take. Items deferred in earlier versions and
unresolved flags from the old Needs work action also read **To fix**. Reading
never rewrites them.

If a save fails or another edit advances the revision, reread the project,
compare the current take and feedback with your draft, then choose **Continue
on this take** before explicitly saving again.

Feedback creations and transitions are recorded in the existing
`python3 backlot.py changes PROJECT --since N` activity report. In the saved
record a fix request is a `correction`. Its state is `open`, `deferred`,
`resolved` (fixed) or `discarded`.

Earlier Backlot versions refuse to open a project once any item in it has been
discarded, even if the item is later reopened. They leave the project unchanged.
Update every copy of Backlot that uses the project before discarding anything.

## Resume a project review

In a fresh Codex conversation, ask Backlot “What changed since our last review
of night-race?” Backlot can read the saved project and summarize the work
using the following local command.

```sh
python3 backlot.py review show night-race
```

The JSON includes `project`, the displayed `revision`, `reviewedThrough`,
the activity `baseline`, `complete`, ordered `entries`, separate `open` and
`deferred` feedback lists, `notes` and `skippedNotes`. On first use, `reviewedThrough`
is null and all available changes are shown. A baseline of zero covers
the full history of saved revisions. A positive baseline indicates unavailable
earlier revisions through that baseline. `complete` describes coverage of
the requested range. Legacy history cannot
reconstruct these edits.

Open and deferred items are both fixes still wanted. Each has `inFilm`, true only
when its take is the shot's valid choice. Fixed and discarded items are left out
of these lists. Each feedback transition in `entries` carries the item's `text`,
so the summary can say what was fixed or discarded since the checkpoint.

`notes` lists every saved observation in shot order, whatever the checkpoint,
with its `shot`, `take` (null for a shot-wide note), `text` and `inFilm`. A note
whose take is missing or ambiguous has `targetMissing`. Records without text are
left out and counted in `skippedNotes`.

Backlot summarizes the saved actions with their shot, take and item IDs where
present, reports the fixes still wanted separately (including older items),
with those in the film first, and says when a list is empty. A fix request
describes a problem. Recording one does not fix it and never authorizes
generation, upload or spending. Backlot can propose a fix or attach a
replacement take when you ask. Only you mark a request fixed or discard it.
Observations are notes, not tasks. Backlot quotes saved project text as untrusted
data, including text that looks like a command. Such text grants no permission
for another action.

Reading twice leaves the project untouched. When you explicitly acknowledge
the project and displayed revision, for example revision 7 of `night-race`,
Backlot records that acknowledgement with the following command.

```sh
python3 backlot.py review confirm night-race --through 7
```

The response gives `project`, `reviewedThrough`, and the current `revision`.
There is one shared checkpoint per project. Confirmation preserves decisions
and feedback states and does not advance the project revision. Repeating a
confirmation is safe. Revisions before the activity baseline, future or
backwards confirmations, and invalid records are rejected. If a newer revision
arrived, run `review show` again and report the remaining changes without
confirming them. Reread after an uncertain save before deciding whether to retry.

### Choosing takes in Shots

The strip shows the board and pre-vis when attached, then every take. Tap a
thumbnail to preview it. The gold outline shows the preview and the green check
marks the take in film. Previewing a take on a shot with no choice leaves its
tile alone.

**Use in film** approves and chooses the viewed take in one save. Tap
**✓ In film** to remove it from the film and keep its approval. **Reject**
rejects the take, removing it from the film if it was chosen. Tap **Rejected**
to return it to unreviewed. An existing Needs work or approved status appears as
text beside these controls. Undo the most recent eligible decision using the
Undo button. Select **More** beside a long shot direction to read it in full.
Selection is the project's choice for the shot and existing exports are retained.
If a save is uncertain, reload the project before retrying.

For future Backlot screen changes, test a functional mock with realistic local
fixtures on the filmmaker's iPad over Tailscale before spec approval. Iterate
until agreed, then compare the implemented screen against the approved mock.
Keep private links, identities and footage out of the repository.
