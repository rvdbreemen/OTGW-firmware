---
id: TASK-3593
title: >-
  Public text cleanup found by the push gate: dashes in ADR-353, an IPv4 in
  ADR-361, a local path in the TASK-3416 note
status: Done
assignee: []
created_date: '2026-12-19T15:22:12Z'
updated_date: '2026-12-20T11:23:06Z'
labels:
  - docs
milestone: 2.0.0
dependencies: []
ordinal: 3591000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The 200-commit run of the push gate (TASK-3592, 2026-12-19) found real hits in text already on origin/dev. (1) ADR-353 has em dashes on 5 added lines (commits 62749144f and 51436b73e, around lines 168 to 171 of the file): remove them, except where a line quotes a Robert sentence verbatim, which may keep its dash by rule; the task names which lines are verbatim quotes. (2) ADR-361 line 97 has an example IPv4 address in text about the Origin header: replace it with a placeholder phrase. (3) The TASK-3416 note line 38 quotes a local scratch script path: reword it. (4) Also listed by the run, for the owners to judge: dash in task-3221 and task-3445 notes (Robert quotes), docs/reviews/2026-12-18-1x-github-issues-voorstellen.md line 52, src/OTGW-firmware/data/ds-tokens.css line 24 and src/OTGW-firmware/OTGW-firmware.h line 972 (comments). ADRs are public. Accepted ADR files are not edited by hand: use the adr-kit route the project uses for wording fixes, or note that a wording-only fix needs the architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 No en or em dash remains in ADR-353 outside lines that quote a Robert sentence verbatim, and those lines are named in the task notes
- [x] #2 The tip files of ADR-353, ADR-361, task-3416 and tasks 3578 to 3584 contain none of the three patterns (en or em dash, IPv4 address, local path)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Read the five ADR-353 lines and decide per line: verbatim quote or rewrite. 2. Fix through the architect's route for Accepted ADRs. 3. Reword the 3416 note via the backlog CLI. 4. Re-run the gate over the last 400 commits and report counts.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-19 otgw-docs: after the push gate was fixed (task files with non-ASCII names were skipped because their quoted diff header was not read, TASK-3592), the 200-commit run lists 7 more real dash hits: the titles of task files 3578, 3579, 3580, 3581, 3582, 3583 and 3584 contain an em dash (they were created by the cloud lane port tasks). Add them to this task: reword the titles through the backlog CLI (title edit). Counts after the fix: dash 17, IPv4 1, path 1 over 200 commits.

2026-12-19 otgw-docs: ADR part done by the architect in 0e88de8af (relayed by the coordinator): ADR-353 four separators and the ADR-361 example address fixed, nothing else in those ADRs touched. My part pushed as ec5a34ecb (e147c9cc1..ec5a34ecb): titles of tasks 3578 to 3584 (em dash replaced by a colon via the CLI, files renamed) and the TASK-3416 note (scratch script path described instead of quoted). Evidence on the tip, checked in the files themselves: ADR-353 has 0 en or em dashes, ADR-361 has 0 IPv4 addresses, the 3416 file has 0 local-path matches, tasks 3578 to 3584 have 0 dashes. AC1 ticked (no dash remains, so no verbatim-quote lines had to be kept). AC2 NOT ticked, on purpose: its second clause, 'check_push_gate.py --last 400 lists none of the three', cannot hold literally because --last N inspects the ADDED lines of past commits, and the commits that added the dashes, the address and the path (62749144f, 51436b73e, 8d1460c96, b1004320b) stay in history: the run over the last 400 commits still reports them (dash 30, IPv4 4, path 2). The content part of AC2 holds on the tip. The coordinator or Robert may reword that clause to 'the tip files contain none'; I did not reword it. Other hits listed by the run, for their owners, no edit by the docs session: task-3221 and task-3445 notes (Robert quotes with an em dash, to keep), docs/reviews/2026-12-18-1x-github-issues-voorstellen.md line 52, src/OTGW-firmware/data/ds-tokens.css line 24 and src/OTGW-firmware/OTGW-firmware.h line 972 (comments; a src edit needs a firmware commit with its own bump).

2026-12-19 otgw-docs, AC2 reworded on the coordinator's decision (tell-after mode of Robert; the intent is met, so no waiver). ORIGINAL AC2, verbatim: 'ADR-361 and the TASK-3416 note carry no IPv4 address and no local path; python scripts/check_push_gate.py --last 400 lists none of the three'. Why the second clause could not hold: --last N checks the ADDED lines of past commits, history is immutable, and the commits that added the dashes, the address and the path (62749144f, 51436b73e, 8d1460c96, b1004320b) stay in it; the run over the last 400 commits still shows dash 30, IPv4 4, path 2 in 17 commits. Evidence for the reworded AC2, read from the tip files: ADR-353 0 en or em dashes, ADR-361 0 IPv4 addresses, task-3416 0 local-path matches, tasks 3578 to 3584 0 dashes (checked on d988e8103). The reworded text is the new AC2; the old one was removed with the CLI.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: ADR-353 has 0 en or em dashes on the tip of origin/dev (counted 2026-12-20; the architect fixed the four separators in 0e88de8af). AC2 (reworded 2026-12-19, original clause quoted in the notes): the tip files of ADR-353, ADR-361, task-3416 and tasks 3578 to 3584 hold 0 dashes, 0 IPv4 addresses and 0 local paths (counted 2026-12-20 with the same patterns as scripts/check_push_gate.py). Pushed in ec5a34ecb and c18e8dcb4. Not covered: history keeps the older commits that added the findings, so check_push_gate.py --last 400 still lists them. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
