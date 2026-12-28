---
id: TASK-3839
title: >-
  Docs, web page and posts: the boards are called Original OTGW and OTGW32,
  never OTGW Classic
status: In Progress
assignee:
  - '@otgw-docs'
created_date: '2026-12-24T23:45:17Z'
updated_date: '2026-12-28T21:30:57Z'
field_updated_at:
  status: '2026-12-25T08:59:04.207Z'
  content: '2026-12-28T21:30:57.879Z'
labels:
  - docs
  - webui
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3795000
workflow_history:
  - at: '2026-12-24T23:45:18Z'
    status: To Do
  - at: '2026-12-25T08:59:04Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T09:04:53Z'
    checked: {ac: [6]}
  - at: '2026-12-28T21:30:57Z'
    checked: {ac: [5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session, 2026-12-25 00:38: "In de handleidingen en uitingen moet je altijd the Orginal OTGW en OTGW32 gebruiken. Nooit "OTGW Classic"."

The two boards are called "Original OTGW" and "OTGW32" everywhere a user reads, in Dutch too ("de Original OTGW"). Also no loose "a Classic".

Parts: manuals, README and other user documents, and the gate (otgw-docs); web page and firmware texts (otgw-webui); public posts (BlueFlame).

Stays as it is: ADRs, published release notes, code identifiers and setting values such as otgw-classic, esp32-classic and boardmode, and "the classic UI", which is the old web page. The file names of chapter 12 stay too, so that existing links keep working.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The English and Dutch manuals, docs/MANUAL.md and README.md call the boards Original OTGW and OTGW32; build_manual.py --check passes and no link or anchor is broken
- [ ] #2 The texts of the web page in all languages and the firmware texts that a user reads use the same names; setting values and API values do not change
- [ ] #3 A test goes red when a manual, the README, a web page text, the [Unreleased] part of the CHANGELOG or a new release note calls the board Classic. It is shown red on the text before the change and green after it
- [ ] #4 The manual quotes the choices of the setting Hardware board exactly as the web page shows them, in the same build
- [x] #5 New public posts use the names, and the texts that writers copy from (release skill, post templates) are changed
- [x] #6 The three rule files say Original OTGW
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-25 00:54, on the board name on the website and on old release pages: "Wel website, geen oude pagina's (Recommended)". The website changes too (otgw-ux-designer); release pages that are published stay as they are.

Robert, interactive in the coordinator session, 2026-12-25 02:02, on the name in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md: "Ja, vervangen (Recommended)". Only the product name "OTGW Classic" becomes "Original OTGW"; no rule changes and code names such as otgw-classic stay. The coordinator makes this change; the commit follows here.

#6: the coordinator changed the name in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md in fca054c11 (on dev, 2026-12-25). Read back on dev: no "OTGW Classic" is left in the three files. The coordinator reports tests/test_adr_governance.py 21 passed.

2026-12-25 otgw-docs, for #5: the release skill is changed and the posts since the rule use the names (one post of 00:32 was corrected at 00:41). Still open: the drafts for the RC3 texts of 2026-12-24 say "OTGW Classic". #5 is ticked when the RC3 texts are out with the right names.

2.0.0 gate 2026-12-28 (otgw-docs): In Progress, AC #1 to #5 open (#6 ticked). Done so far: the release skill and the posts since the rule use Original OTGW and OTGW32, and the RC5 and 2.0.0 notes and CHANGELOG use the names. Remaining: manuals, docs/MANUAL.md and README (manual check), web page texts in five languages and firmware texts, the red/green test, the Hardware board choices in the manual, post templates. Class b (docs and test work, no firmware risk): otgw-docs for #1, #4, #5, otgw-webui for #2, otgw-dev for #3. Not a release blocker; finish in the window or move to 2.0.1. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

Waiver after Robert's interactive answer, 2026-12-28 22:30 (CLI), verbatim: "2 B". Q2 of the interactive batch 22:27 (option B: close tomorrow morning the bench and host evidence tasks, and waive the code items TASK-3299.2, TASK-3023, TASK-3116 AC3, TASK-2949.4 and .5, TASK-3839 AC5). Waived for 2.0.0: AC #5 only. Risk that stays: the texts that writers copy from (post templates) are not all changed; new public posts must keep using Original OTGW and OTGW32 by hand. Follow-up: 2.0.1. NOTE for the coordinator: at origin/dev 89d1ac75a AC #1 to #4 of TASK-3839 are still UNTICKED (only #6 was ticked); the premise that AC1-4 were already ticked does not hold on origin/dev, so the task is not marked Done here.

Waiver AC5 (Robert, interactive 22:30): "2 B" for "New public posts use the names, and the texts that writers copy from (release skill, post templates) are changed"
<!-- SECTION:NOTES:END -->
