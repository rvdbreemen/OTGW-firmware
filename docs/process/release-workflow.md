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
- Release type assessment (patch / minor / major), mandatory before freezing the candidate (Robert, DM 2026-12-29 ~23:00 CET: "En let op, voor een release moet je altijd de inschatting nog doen of het een patch is, een minor of a major release."): classify the changes since the previous stable by SemVer - breaking changes -> major; new functionality or visible behaviour additions -> minor; bug fixes/tooling/docs only -> patch. Record the assessment and a one-line justification in the release notes and the tracking task BEFORE choosing the version number; the post-publication dev bump follows the same level (+1), at least a patch.
- After publishing a release, Phase 7 ALWAYS brings the publication back to dev (cherry-pick the release branch changes: docs and release code) and immediately applies semver: at least one patch level up and the beta numbering reset to `beta.1` (2.0.1 released -> dev = `2.0.2-beta.1`), all version banners via `scripts/autoinc-semver.py --update-all`, committed and pushed before any next dev build or firmware commit. Dev then counts up `2.0.2-beta.1`, `beta.2`, ... and the next release repeats it (2.0.2 -> `2.0.3-beta.1`). A release is not complete until dev is at `<next patch>-beta.1` with the release content merged back (Robert, DM 2026-12-29 ~22:50: "Bij publicatie van een release moet je dus in de post-publicatie ook altijd de publicatie terug naar dev brengen, en dan gelijk semver toepassen. Dus altijd minimaal een patch level omhoog en beta nummering resetten.").
- Once 2.0.1 starts, dev is `2.0.1-beta.1` and every subsequent dev build counts up from there (beta.1, beta.2, ...); the fast stable release build from `release/2.x` is `2.0.1+<githash>` without prerelease; the next new semver (2.0.2/2.1.0) restarts at `beta.1` (Robert, DM 2026-12-29 ~22:40: "Dus als je builds doet, dan moet het wel met een reset naar beta.1 en verder.").
