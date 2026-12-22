---
id: TASK-3654
title: >-
  Docs: geek-level companion page for the agentic workshop, linked from the
  simple page
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T22:52:00Z'
updated_date: '2026-12-21T23:08:00Z'
labels: []
dependencies: []
ordinal: 3640000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Maintainer request 2026-12-21: a second HTML page at a highly technical level with code and prompt examples, reachable from logical places on agentic-setup.html; pages in English only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 agentic-setup-geek.html exists and every section, persona card and route of the simple page links to its matching part
- [x] #2 Code excerpts are copied verbatim from the repo and link to their source; example prompts are marked as written for the page
- [x] #3 Both pages show no page error and no sideways scroll at 1280 and 390 px
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
One static page docs/process/agentic-setup-geek.html, excerpts cut from the source files by script, links added to agentic-setup.html, check in headless Chromium, publish.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Pages also proposed for the public site: otgw-site branch claude/agentic-workshop, imported with tools/import_workshop.py.

2026-12-21 fact check by three independent readers against the source: 134 claims checked, corrections applied to both pages and the workflow plate (beta soak waiver, stable gates, hook and gate scope, 24 hour rule, ADR amendments, Discord task commands, device addresses removed).

2026-12-21: links to the geek page made less prominent at Robert's request: small muted text links instead of pills with an emoji.

2026-12-21: both pages now name the two support rooms and their language: Dutch in #nederlandse-ondersteuning, English elsewhere (Robert, interactive).

2026-12-21: links to the geek page restyled as a sticker with the emoji (Robert chose option C).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: headless check followed all 25 distinct links from the simple page (sections, 10 persona cards, 6 routes), no dead anchors. AC2: excerpts are cut from the files at commit d26d7978b0 by script, each figure links to its lines; example prompts carry the caption Example. AC3: Chromium at 1280 and 390 px: no page errors, scroll width equals viewport. Not verified: the links inside the published claude.ai page, only the local files were clicked.
<!-- SECTION:FINAL_SUMMARY:END -->
