---
id: TASK-3851
title: >-
  A dead cable that is pulled and put back still leads to a restart when it gets
  no address
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-25T07:23:24Z'
labels:
  - network
  - otgw32
milestone: 2.0.0
dependencies: []
references:
  - ADR-404
  - ADR-400
  - ADR-364
priority: medium
ordinal: 3807000
workflow_history:
  - at: '2026-12-25T07:23:26Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The gateway judges the network cable dead and tries the stored WiFi, which cannot be reached. Somebody pulls the cable and puts it back within about a minute, and the cable gets no address. Then no restart follows any more:

- putting it back ends the steps of ADR-364, with their restart after two failed WiFi attempts (`ethHeldAttemptGivesUp()`);
- ADR-400 leaves this cable out, because it was judged dead (`away.left` is false).

The emergency network opens and heating goes on, but the cable stays unused until somebody restarts the gateway or WiFi comes back. Found by otgw-dev by reading the code; not reported by a user.

Repair (ADR-404): when the cable is put back and the hold ends (`ethHoldUpdate()`), the exception ends too and the clock of ADR-400 starts at that moment. The rest of ADR-400 stays.

Robert, interactive, 2026-12-25, about 08:20: "Taak voor 2.0.0".

The test bench has no cable, so what a real gateway does in this case stays unproven.

Built after TASK-3846, TASK-3838, TASK-2038 and TASK-3790.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red then green, with the functions of the firmware itself: judged dead, cable out and in within a minute, WiFi out of reach, no address. Old code: no restart. New code: exactly one restart, before the emergency network opens
- [ ] #2 The same when the cable was out so shortly that no 5 s check saw it: one restart, and not earlier than the times of ADR-400 counted from the moment the cable was put back
- [ ] #3 A dead cable that nobody touches still gets the restart of ADR-364 after two failed WiFi attempts, and only that one
- [ ] #4 No restart when WiFi is connected, when the cable gets an address, when the limit of 3 is reached, or a second time after a restart without a cable that worked
- [ ] #5 The existing tests for the cable are green
- [ ] #6 Image size and static RAM are measured against the build before it, and both stay under their limits
- [ ] #7 Release notes and manual do not say that this repairs a hang that users reported
<!-- AC:END -->
