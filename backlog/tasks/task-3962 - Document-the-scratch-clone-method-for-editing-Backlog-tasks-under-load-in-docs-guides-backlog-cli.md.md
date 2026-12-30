---
id: TASK-3962
title: >-
  Document the scratch-clone method for editing Backlog tasks under load in
  docs/guides/backlog-cli.md
status: To Do
assignee: []
created_date: '2026-12-30 14:10'
labels:
  - tooling
  - docs
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Claude-dev-2's working method for editing existing Backlog tasks under high load: scratch clone (git clone --shared --no-checkout --single-branch -b <lane>), sparse-checkout backlog/ .githooks/ scripts/, remote_operations false in backlog/config.yml, run the CLI there, commit the task file, then git fetch from the clone to bring the task file into the own lane and commit. Limits: not for task create; first check whether another branch has a newer version of the same task. The CLI stays the only writer of backlog/tasks and the real commit goes through the hooks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/guides/backlog-cli.md describes the scratch-clone method, its limits and that the CLI remains the only writer.
<!-- AC:END -->
