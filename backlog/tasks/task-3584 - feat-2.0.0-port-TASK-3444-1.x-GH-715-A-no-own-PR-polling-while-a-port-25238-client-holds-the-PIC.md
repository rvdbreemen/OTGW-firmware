---
id: TASK-3584
title: >-
  feat-2.0.0: port TASK-3444 (1.x, GH #715 A): no own PR= polling while a
  port-25238 client holds the PIC
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T09:17:16Z'
updated_date: '2026-12-21T13:02:19Z'
labels:
  - github
  - port-1x
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1477000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GH #715 A applies to dev on PIC boards: queryOTGWgatewaymode(), queryNextPICsetting() and pollPicTempSensor() send PR= commands whose answers are echoed to port 25238 and confuse pyotgw/HA. Port the guard on OTGWstream.connectedCount() > 0 (SimpleTelnetCore has connectedCount()). Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 While a port-25238 client is connected, the firmware sends no periodic PR= of its own (the first gateway-mode query still runs when unknown).
- [x] #2 Host test: fails on origin/dev, passes on the fix.
- [x] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red/green 2026-12-19 15:00, WSL python3, single file, temp worktree detached at the fix commit; red = src/OTGW-firmware restored from the parent commit (git checkout <fix>^ -- src/OTGW-firmware) with the fix commit's own tests; green = src restored from the fix commit. d802dfaed tests/test_pr_polling_stream_guard.py (guard reads connected clients of the enabled port, PR=M poll, settings cycle, PR=E): red Ran 4 FAILED (failures=3, errors=1); green Ran 4 OK. Bench AC3 open. Code landed on origin/dev, only the bench AC waits: the field proves it (In Review per Robert rule 17 Dec 08:45).

Decision Robert, interactive 20:33 2026-12-19, on the open question whether the PR=D/E return-water poll (pollPicReturnSensor, TASK-1314) should also pause while a client holds port 25238: "9. Nee". So it is not guarded; the 2.x port of #715 A pauses only the gateway-mode query, the PIC temperature sensor poll and the PIC settings readout.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs on the coordinator's order, under Robert, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." His hard stop (09:38): "harde stop is al er geen groen / rood test zijn die een fix of change of code aantonen." Code: d802dfaed is an ancestor of the public tag v2.0.0-beta.694 (git merge-base --is-ancestor, checked 2026-12-21). Red/green: tests/test_pr_polling_stream_guard.py, fails on origin/dev, passes on the fix (red/green 2026-12-19, task notes). The earlier ACs were ticked with the evidence in the notes. Open AC met by the rule (bench test = host test, field = the public beta): #3 Bench: verified on a 2.x unit by the bench-tester. Not verified: this AC on a real unit; no bench run and no field report was read for this close. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
