# Moved: the release steps live in the release skills

This page described the 1.x flow with a merge of `dev` into `main`. That flow is gone. Use:

| Release | Skill |
|---|---|
| Public 2.x beta, from `dev` | `.claude/skills/beta-release-2x/SKILL.md` |
| Stable 2.x, from `release/2.x` | `.claude/skills/release-2x/SKILL.md` |
| Stable 1.x (ESP8266) | `.claude/skills/release/SKILL.md`, which points to the `otgw-1.x.x` worktree |

The old text is kept as history in [`docs/archive/release-workflow-1.x.md`](../archive/release-workflow-1.x.md) (moved 2026-12-22, TASK-3679).

## Retros

Publication retros are kept in `OTGW-field-data/_retro/` (outside the repository). The v2.0.0 publication evaluation (2026-12-29) is `OTGW-field-data/_retro/2026-12-29-2.0.0-publication.md`; its findings are turned into the publication completeness gate in `.claude/skills/release-2x/SKILL.md` (Phase 5c) and `docs/releases/2.0.0_RELEASE_CHECKLIST.md` (TASK-3944).

### Versioning and build numbering (Robert, DM 2026-12-29 ~22:35 CET)

- The build numbering follows semver: the build id is the semver of the line plus the githash (`2.0.1+<hash>`); the release build has no prerelease part.
- Every new semver resets the prerelease numbering (`2.0.1-beta.1`, `beta.2`, ...); never continue the old beta series across a semver change.
- A fast minor may skip a public beta/RC build and go straight from the tested dev commit to the stable release build on `release/2.x` (2.0.1 does this: the coordinator does a version commit on dev with `version.h` PATCH 1 and prerelease `beta.1` via `autoinc-semver.py --update-all`; the `release/2.x` freeze drops the prerelease to `2.0.1`).
- The 2.0.1 release notes and CHANGELOG name a stable 2.0.1, not a beta.
- Once 2.0.1 starts, dev is `2.0.1-beta.1` and every subsequent dev build counts up from there (beta.1, beta.2, ...); the fast stable release build from `release/2.x` is `2.0.1+<githash>` without prerelease; the next new semver (2.0.2/2.1.0) restarts at `beta.1` (Robert, DM 2026-12-29 ~22:40: "Dus als je builds doet, dan moet het wel met een reset naar beta.1 en verder.").
