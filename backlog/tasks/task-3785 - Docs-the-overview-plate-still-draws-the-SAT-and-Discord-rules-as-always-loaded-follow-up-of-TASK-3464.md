---
id: TASK-3785
title: >-
  Docs: the overview plate still draws the SAT and Discord rules as always
  loaded (follow-up of TASK-3464)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T23:18:12Z'
updated_date: '2026-12-23T23:22:42Z'
field_updated_at:
  status: '2026-12-23T23:22:25.316Z'
  content: '2026-12-23T23:22:42.984Z'
labels:
  - docs
  - agentic
dependencies: []
priority: low
type: docs
ordinal: 3742000
workflow_history:
  - at: '2026-12-23T23:21:50Z'
    status: In Progress
  - at: '2026-12-23T23:22:25Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Since TASK-3464 .claude/rules/sat-ground-truth.md and discord.md have a paths: header and load with the files they are about. tools/agentic-plates/plate_overview.py, its images and the Mermaid diagram in docs/process/agentic-setup-reference-2026-12-21.md still show them as loaded in every session. Robert, interactive in the wt-docs-agentic session on 2026-12-24, chose: Nu herstellen (Recommended). Documentation only, no firmware.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 plate_overview.py lists only openwolf as always loaded and lists sat-ground-truth and discord as path loaded, matching the paths: headers in .claude/rules
- [x] #2 The overview SVG, PNG, 2x PNG and PDF are regenerated from the script and looked at: changed labels readable, no overflow, nothing else changed
- [x] #3 The Mermaid diagram of the reference document shows the same division
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Prove that the generator reproduces the committed SVG. 2. Change the labels. 3. Regenerate the four images and compare with the old PNG. 4. Correct the Mermaid diagram. 5. Gates and push through a coordinator slot.
<!-- SECTION:PLAN:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: plate_overview.py names openwolf as the only always-loaded rule and puts sat-ground-truth and discord under path-loaded; compared with the paths: headers in .claude/rules (openwolf.md has none, the other four do). The link label now says core rules, the header names the date of the rule loading (2026-12-22).

AC2: the unchanged script first reproduced the committed SVG, apart from its embedded c2pa metadata block, which the regenerated file no longer has. SVG, PNG, 2x PNG and PDF regenerated on 2026-12-24 with the Python Playwright package and the same HTML and settings as render.js and render_pdf.js, because the npm package is not installed on this machine. A pixel comparison of the old and new SVG through the same renderer shows changes only at the header line, the two rule cards and the link label. PNG and PDF looked at: readable, no overflow. The 2x PNG was rendered but not looked at.

AC3: the Mermaid diagram in the reference document has the same two labels; the block was not rendered, only label text changed.

Not refreshed: the other numbers on the plate stay as of 2026-12-21.

Correction to AC2: the 2x PNG was looked at as well after this summary was written; readable, no overflow.
<!-- SECTION:FINAL_SUMMARY:END -->
