# Security

Read from the base branch, so a change cannot relax its own rules. Edit or accept this seed.

## Sensitive paths

A change touching these triggers the security pass and is flagged on the PR.

- `**/auth/**`, `**/session*/**`
- `**/api/**`, `**/routes/**`, `**/handlers/**`
- `**/templates/**`, `**/*.html`, `**/logging/**`
- `**/secrets/**`, `**/crypto/**`, `.env.example`
- `**/payments/**`, `**/billing/**`
- `.github/**`, `.gitlab-ci.yml`, `AGENTS.md`, `CLAUDE.md`, `.codex/**`
- `package.json`, `package-lock.json`, `pyproject.toml`, `requirements*.txt`, `Cargo.toml`, `go.mod`
- `backlot.py`, `Backlot.command`, `web/**`, `.agents/skills/backlot/**`
- `providers/**`, `adapters/**`, `fal.mjs`, `temper.toml`

## Backlot review checks

- Keep the review server on loopback. Check origin, host, media access and path handling when routes or project loading change.
- Keep local project data, source footage, signed URLs and credentials out of Git, logs and browser responses. Follow AGENTS.md for provider key storage.
- Require permission before uploading references. Review decisions must never authorize rendering, spending, retries or provider changes. Apply the per-video approval rules in AGENTS.md.

## Approval classes

Kinds of change flagged at the PR. Never a stop.

- migrations
- CI files
- new dependencies
- permission or auth rules

## Precedents

Confirmed security fixes and "intended" notes for false alarms. Empty for now.
