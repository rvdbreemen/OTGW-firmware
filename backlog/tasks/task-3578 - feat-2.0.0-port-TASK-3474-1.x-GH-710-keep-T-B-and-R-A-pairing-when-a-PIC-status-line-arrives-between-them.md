---
id: TASK-3578
title: >-
  feat-2.0.0: port TASK-3474 (1.x, GH #710): keep T/B and R/A pairing when a PIC
  status line arrives between them
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T09:16:57Z'
updated_date: '2026-12-21T13:01:38Z'
labels:
  - github
  - port-1x
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1471000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GH #710 applies to dev: OTGW-Core.ino processOT() calls flushDelayedOTframe() for every non-frame line (if (!isOTframe) flushDelayedOTframe();), so a PIC status/echo line between a T frame and its R answer breaks the pairing and the gateway-substitution check. Port the 1.x park-and-defer fix (TASK-3474). Watch the satPm25NoteFrame pairing. Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Non-frame lines that arrive while a held T/B frame is younger than 500 ms are parked (bounded) and processed after the pair, keeping log order.
- [x] #2 Host test compiles the real processOT path: fails on origin/dev, passes on the fix.
- [x] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red/green 2026-12-19 15:00, WSL python3, single file, temp worktree detached at the fix commit; red = src/OTGW-firmware restored from the parent commit (git checkout <fix>^ -- src/OTGW-firmware) with the fix commit's own tests; green = src restored from the fix commit. af1e05d05 tests/test_ot_pairing_deferred_lines.py (s1 answer between T and R, s2 window closes): red Ran 2 FAILED (failures=2); green Ran 2 OK. tests/test_ot_log_order.py: Ran 1 OK on both (regression guard, not red on parent). Not verified: the explicit bound of the parked-line queue is not named by a test; bench AC3 open. Code landed on origin/dev, only the bench AC waits: the field proves it (In Review per Robert rule 17 Dec 08:45).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs on the coordinator's order, under Robert, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." His hard stop (09:38): "harde stop is al er geen groen / rood test zijn die een fix of change of code aantonen." Code: af1e05d05 is an ancestor of the public tag v2.0.0-beta.694 (git merge-base --is-ancestor, checked 2026-12-21). Red/green: AC #2 host test on the real processOT path, fails on origin/dev, passes on the fix (red/green 2026-12-19, task notes). The earlier ACs were ticked with the evidence in the notes. Open AC met by the rule (bench test = host test, field = the public beta): #3 Bench: verified on a 2.x unit by the bench-tester. Not verified: this AC on a real unit; no bench run and no field report was read for this close. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
