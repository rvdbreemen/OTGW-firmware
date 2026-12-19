---
id: TASK-3536
title: >-
  OpenTherm slave reply can be aborted by a stale requestTimestamp: sendResponse
  does not stamp it, process() sees the previous frame's time against the 10 ms
  stall limit (GPTimer path, production)
status: To Do
assignee: []
created_date: '2026-12-18T02:10:59Z'
updated_date: '2026-12-19T14:03:29Z'
labels:
  - opentherm
  - bug
milestone: 2.1.0
dependencies: []
ordinal: 1458000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the Opus refute review of TASK-3534.1 (finding P1, pre-existing). OpenTherm::sendResponse() (src/libraries/OpenTherm/src/OpenTherm.cpp) calls sendFrame() but never sets requestTimestamp; only sendRequestAsync() does. On the slave line requestTimestamp still holds the end of the previous reply when the GPTimer starts. If process() runs within 500 us of sendResponse(), before the first alarm refreshes the stamp, the TX_DATA stall branch (TX_STALL_TIMEOUT_US = 10000) sees newTs - requestTimestamp far above 10 ms and aborts the reply: TIMEOUT through processResponse(), reply dropped. How often a real loop pass is that short is NOT measured. Class A (flag-OFF behaviour changes). Bug rule: reproduce on the OLD code with a host test that drives a slave object and goes red, then fix; plan to the coordinator before any code. Do not fold into TASK-3534.1.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Host test: slave object, sendResponse, process() <500 us later, expect TX_DATA and no abort; red on current library. 2. Count how often process() runs that fast in a real OT-Direct loop (loopOTDirect, OTDirect.ino) before choosing a fix. 3. Plan to the coordinator. 4. Fix: stamp requestTimestamp before gptimer_start in sendFrame (candidate), green test.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Coordinator 2026-12-18 03:12: this text is the plan. Step 2 measures how often the real loop lands process() within 500 us of sendResponse(), ideally with a counter in the 3522 stack (coordinate with otgw-dev, he owns that code; do not edit his lane) or from an existing library stall/timeout counter. Evidence beats the reading.

The fix (stamp requestTimestamp before gptimer_start in sendFrame) is a change inside the OpenTherm submodule: local submodule commit only. A push to rvdbreemen/opentherm_library and the gitlink bump on dev are hard stops that need Robert's yes per action; the coordinator asks him once the frequency is known.

Class A (flag-OFF behaviour changes): no code on a lane that is meant to ship before the coordinator's OK. Parked behind TASK-3534.1 for build slots.

Reproduction on the OLD code (2026-12-18 03:12): host test H15, slave object on the GPTimer path, requestTimestamp 1 s old, sendResponse then process() 200 us later: txStatus leaves TX_DATA. RED with flag off (7 passed / 1 failed) and flag on (55 / 1). Log and repro patch in OTGW-field-data/_comms/task-3534_rmt_spike/ (TASK-3536_H15_*). Not committed into the 3534.1 lane. Frequency in the real loop: not measured.

Milestone set by Robert, interactive CLI, before 15:01 (table 'Milestones' answered 'Ja, zo toepassen')
<!-- SECTION:NOTES:END -->
