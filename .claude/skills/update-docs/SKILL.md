---
name: update-docs
description: Documentation update of the 1.x (ESP8266) line. Points to the skill in the otgw-1.x.x worktree; for 2.x use update-docs-2x
disable-model-invocation: true
---

# /update-docs: 1.x documentation (redirect)

**This file is a pointer, not the process** (TASK-2955.1, 2026-12-22). For the 2.x line (`dev`, `release/2.x`) use `/update-docs-2x`.
The 1.x skill lives on the `otgw-1.x.x` branch and only that copy is authoritative:

```bash
WT=$(git worktree list --porcelain | awk '/^worktree /{p=$2} /^branch refs\/heads\/otgw-1\.x\.x$/{print p}')
cat "$WT/.claude/skills/update-docs/SKILL.md"
```

Without that worktree: `git show origin/otgw-1.x.x:.claude/skills/update-docs/SKILL.md`. Follow that file from the start, in the 1.x worktree.
