# Moved: the release steps live in the release skills

This page described the 1.x flow with a merge of `dev` into `main`. That flow is gone. Use:

| Release | Skill |
|---|---|
| Public 2.x beta, from `dev` | `.claude/skills/beta-release-2x/SKILL.md` |
| Stable 2.x, from `release/2.x` | `.claude/skills/release-2x/SKILL.md` |
| Stable 1.x (ESP8266) | `.claude/skills/release/SKILL.md`, which points to the `otgw-1.x.x` worktree |

The old text is kept as history in [`docs/archive/release-workflow-1.x.md`](../archive/release-workflow-1.x.md) (moved 2026-12-22, TASK-3679).
