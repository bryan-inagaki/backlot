# Plan: Structured brief and CLI

## Task 1: Save structured creative briefs safely across the CLI and studio

- **Goal:** Deliver #6 as one usable local workflow. Add optional brief fields and documented show and update commands. Preserve legacy records, untouched editor values and explicit next actions. Serialize all supported writes to existing projects with bounded waits, atomic replacement and independent attachment artifacts.
- **Spec:** [creative-briefs#Structured] [creative-briefs#Record] [creative-briefs#Local] [creative-briefs#Persistence]
- **Files:** `backlot.py`, `test_backlot.py`, `web/app.js`, `.agents/skills/backlot/assets/project.json`, `README.md`
- **Tests:** Exercise the real CLI for partial and complete round trips, exact Unicode and whitespace, clear vs omit, warnings and safe output. Check 65536 and 65537 bytes, invalid JSON, keys, types and revisions. Alternate studio and CLI writes to a legacy project. Preserve irregular questions, unknown data, media and selections, untouched CRLF and multiline continuity, and explicit next actions on first shot. Test competing processes at one revision, timeout, interruption and recovery. Race two different mocked attachments for one take and verify the winning thumbnail. Use temporary fixtures without real media.
- **Acceptance:**
```
python3 -m unittest
node --check web/app.js
```
- **Tier:** complex — cross-process consistency and legacy data preservation span both interfaces.
- **Depends:** none

## Decisions made while planning

Keep the shared writer change and its CLI consumer together so the new command never ships with unsafe competing writes. The existing studio needs only preservation fixes. Guided discovery, structured studio controls and approval are separate PRs.
