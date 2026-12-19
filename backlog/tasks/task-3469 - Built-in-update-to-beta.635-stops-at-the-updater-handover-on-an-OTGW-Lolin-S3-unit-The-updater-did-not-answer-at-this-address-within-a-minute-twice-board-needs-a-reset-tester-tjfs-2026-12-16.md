---
id: TASK-3469
title: >-
  Built-in update to beta.635 stops at the updater handover on an OTGW + Lolin
  S3 unit: 'The updater did not answer at this address within a minute' twice,
  board needs a reset (tester tjfs, 2026-12-16)
status: To Do
assignee: []
created_date: '2026-12-16T14:09:23Z'
updated_date: '2026-12-16T14:56:17Z'
labels:
  - firmware
  - update
  - tester-report
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1379000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester report: the built-in update to beta.635 on an OTGW with a Lolin S3 stops at the updater handover, twice, and the board needs a reset before WiFi works again. Cause unknown; no capture yet. Facts from the coordinator, not re-verified by the architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 From the tester via BlueFlame: device/info (fwversion, partition_layout) and a log of the failed attempt; also the version before the update, zip or GitHub source, and the step shown
- [ ] #2 Reproduced on a bench unit through the same page and path (only the bench-tester flashes), or a stated reason it cannot be reproduced
- [ ] #3 A decision, fix or documentation, taken after the capture; no cause analysis before a capture
- [ ] #4 Reproduced or not reproduced on .76, with the differences from the tester's unit named (board, partition layout, source option, starting version)
- [ ] #5 Robert decides whether a hotfix beta is needed: the GitHub source option is the common tester route, so if it reproduces the next beta carries a fix first
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Report (tester tjfs, DM 1582760953341149246, verbatim): "Trying to update my OTGW+LolinS3 to beta.635 didn't go well. I use the built in update feature and it says 'The updater did not answer at this address within a minute.'. I have to reset the board before it will talk to me on wifi again. Tried a second time, same thing."

Code (coordinator): the message is in src/OTGW-firmware/webui/update.html l.496: doHandover posts /safeboot, then waitSafeboot(tSb) found no updater. The same tester reports the relay fix works on beta.635 on an OTGW32, so this is a different unit.

Unknown: version before the update, partition layout, zip or GitHub source, step shown, serial log. Hypotheses to test, NOT claims: (1) a layout older than beta.522 needs a USB flash first (needs_usb_from in the Pages manifest); (2) the safeboot partition does not join WiFi; (3) heap at the handover on a 4 MB or 8 MB Lolin. Created by the architect on the coordinator's order, plan only. Agent: Claude (otgw-architect), 2026-12-16.

Second report (tester tjfs, DM 1582762736855810262, verbatim): "I used the github option. It's on 629. Update page only gets as far as on step 1. If I update from the zip file it works. I can't reach the reset button so power cycle it is."

Facts (coordinator): the update went from beta.629 to beta.635 with the GitHub source option and stops at the first step (the handover, update.html l.489-496); the zip route works; recovery is a power cycle. No fwversion or partition_layout line and no log yet.

Bench order (coordinator): the bench-tester reproduces on .76: .76 on 629 from the public release assets, GitHub option to 635, the zip route for contrast, telnet listen-only. No cause claims in this task.

Related: TASK-3470 is expected as the id of the bench finding on .63 (GitHub route 629 to 635 stops at settle, device/info 503); a different symptom from this report, same route. Agent: Claude (otgw-architect), 2026-12-16.
<!-- SECTION:NOTES:END -->
