---
id: TASK-3580
title: >-
  feat-2.0.0: port TASK-3476 (1.x, GH #712): republish RBP flags (ID 6) after
  its discovery config and on HA birth
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T09:17:03Z'
updated_date: '2026-12-21T13:01:53Z'
labels:
  - github
  - port-1x
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1473000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GH #712 applies to dev: publishRBPFlagsState() is gated per bit and ID 6 is usually read only at boot, so its state goes out before the JIT discovery config and requestMQTTRepublishAll() on HA online waits for a new ID 6 frame that never comes. Port scheduleRBPFlagsRepublish()/serviceRBPFlagsRepublish(). Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 RBP flag states are republished a few seconds after the ID 6 discovery config is published and after an HA online transition, from the stored value.
- [x] #2 Host test: fails on origin/dev, passes on the fix.
- [x] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red/green 2026-12-19 15:00, WSL python3, single file, temp worktree detached at the fix commit; red = src/OTGW-firmware restored from the parent commit (git checkout <fix>^ -- src/OTGW-firmware) with the fix commit's own tests; green = src restored from the fix commit. c50e635ac tests/test_rbp_flags_republish.py (republish from cache; wiring): red Ran 2 FAILED (failures=1, errors=1); green Ran 2 OK. Covers a republish after the ID 6 discovery config and a republish-all; a separate HA-birth path is covered only through the republish-all wiring check. Bench AC3 open. Code landed on origin/dev, only the bench AC waits: the field proves it (In Review per Robert rule 17 Dec 08:45).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs on the coordinator's order, under Robert, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." His hard stop (09:38): "harde stop is al er geen groen / rood test zijn die een fix of change of code aantonen." Code: c50e635ac is an ancestor of the public tag v2.0.0-beta.694 (git merge-base --is-ancestor, checked 2026-12-21). Red/green: tests/test_rbp_flags_republish.py, fails on origin/dev, passes on the fix (task notes). The earlier ACs were ticked with the evidence in the notes. Open AC met by the rule (bench test = host test, field = the public beta): #3 Bench: verified on a 2.x unit by the bench-tester. Not verified: this AC on a real unit; no bench run and no field report was read for this close. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
