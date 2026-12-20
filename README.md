# Backlot

A local workspace for planning films, reviewing takes and recording editorial decisions with Codex. Free to use. Maintenance is best effort.

## Open the review desk

Double-click **Backlot.command** on macOS or run the following from this folder with Python 3.10 or newer.

```sh
python3 backlot.py serve --open
```

Open [Backlot](http://127.0.0.1:4270) while the server is running. Stop it with Control-C in Terminal. The server listens only on this computer. No account, provider key or package installation is needed for review. Importing video takes requires FFmpeg and ffprobe on PATH.

- **Shots** opens the selected take. Switch between revisions, storyboard and previs. Approve a take, then select it. Marking that take as rejected or needing work clears its selection. Notes stay with the shot and identify the take when applicable. Times are minutes, seconds and frames. The end frame is exclusive.
- **Film & sound** plays existing files. Changing a dropdown auditions a version. Select a mix to save the preference. Choose embedded audio to hear the export itself. Separate audio playback is approximate and starts at film time zero. Changes to the shot list never rewrite existing exports.
- **Brief** keeps the concept, references and continuity notes together.
- **＋** creates a project. Pick a unique lowercase folder ID. Add shots in order with frame counts, action and camera directions.

## Work with Codex

Open this folder in Codex. Try these prompts with the [project skill](.agents/skills/backlot/SKILL.md).

- `$backlot Start a 45-second film about a night race. Plan the shots first.`
- `$backlot Resume the night race. Which shots still need references?`
- `$backlot Compare the selected cut with the latest experiments.`

Each project lives in `projects/<id>/project.json`. Keep that folder and your source media backed up. The app references files in place. Moving them breaks links. Projects are ignored by Git. Use only trusted manifests. Save browser edits before making external changes and refresh afterward.

## Attach existing files

Example commands for a project named night-race with shot 01 already planned follow. Use your own filenames. IDs are unique within each category. Take IDs are unique within a shot.

```sh
python3 backlot.py link night-race reference front ~/Pictures/front.jpg
python3 backlot.py link night-race storyboard 01 ~/Pictures/board.jpg
python3 backlot.py link night-race previs 01 ~/Movies/blocking.mp4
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

Backlot does not submit jobs, upload media or render films. Editorial approval never authorizes generation. See [AGENTS.md](AGENTS.md) for production rules.
