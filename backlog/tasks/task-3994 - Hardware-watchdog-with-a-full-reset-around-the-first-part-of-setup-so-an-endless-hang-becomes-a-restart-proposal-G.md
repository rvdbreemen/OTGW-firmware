---
id: TASK-3994
title: >-
  Hardware watchdog with a full reset around the first part of setup(), so an
  endless hang becomes a restart (proposal G)
status: In Progress
assignee:
  - '@claude-dev-2'
created_date: '2026-12-31T07:10:00Z'
updated_date: '2026-12-31T19:39:00Z'
labels:
  - boot
milestone: 2.1.0
dependencies: []
priority: high
field_updated_at:
  status: '2026-12-31T07:22:32.755Z'
  content: '2026-12-31T08:16:14.983Z'
workflow_history:
  - at: '2026-12-31T07:22:32Z'
    from: To Do
    status: In Progress
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposal G (OMP-Coordinator 2026-12-31, TASK-3719 follow-up): put the hardware watchdog with a full reset around the first part of setup(), so that an endless hang becomes a restart, also after a crash. It touches the start of every board. Design first, review by Claude-architect, then implementation. Assigned to Claude-dev-2 (after TASK-3979/2.0.5). Milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Design (ADR or task note) reviewed by Claude-architect before implementation.
- [ ] #2 Watchdog covers the first part of setup() on every board; an endless hang resets the board.
- [ ] #3 An ADR for the safety net is written by the architect after the .63 test of TASK-3719 and accepted by Robert before any code lands.
- [ ] #4 Host tests, red on the old code and green on the new: when the net is armed per reset reason, one reset and never a loop, the board hint is ignored after a watchdog reset, the order of the steps, bootStep() is never in a loop, the bootGuard rule, and the net stops before the status light and WiFi start.
- [ ] #5 The time limit comes from the slowest good step measured on .63 and .76; the numbers are in this task.
- [ ] #6 Bench on .63 and .76 with a test image that hangs on purpose: silent on the old code; one reset, a normal start and the right step in the reboot log on the new code; the settings of a waiting filesystem update stay complete; 20 normal restarts and one web update without the net acting.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:12 before code: a Proposed ADR that Robert accepts + review by Claude-architect. Six conditions from the architect: fixed 30 s window idea; reset reason 0x10 does not re-arm; OTA-RTC risk; safeboot; a safety net next to TASK-3709; measure the slowest good start on .63/.76. The ADR only after the .63 test if the hang reproduces. TASK-3719 stays separate and keeps running.

2026-12-31 claimed by Claude-dev-2. Design: OTGW-field-data/_comms/boot-safety-net-design-20261231.md. Reviewed by Claude-architect on 2026-12-31 07:15 UTC: accepted as the base for the ADR; the six points of the review are worked in. AC1 is ticked together with the ADR, because the review covers the design and not the ADR text.

Changed against the note of 07:12, with the architect's agreement: the reset is RESET_SYSTEM (reset code 0x09) in place of RESET_RTC (0x10), so the RTC records (fsOta, counters, bootGuard) should stay. TASK-1904 measured code 0x09 for this reset on .61 and .63; that the RTC memory survives is not shown yet and is bench case 6. The net is not armed after 0x09 or 0x10, and not when a filesystem update waits. The time counts per step of setup(), not one fixed window, and no number is chosen before the measurement.

Limits: it does not cover the Arduino start before setup() or safeboot, it does not remove the cause of GitHub #738 and it does not replace TASK-3709. Nothing built, flashed or measured. No src code before the ADR is accepted by Robert.

2026-12-31 09:00 (Claude-dev-2): the addresses that the debugger step needs are looked up for that image (sha256 eaab62d2..., equal to the ledger): _comms/task-3994-beta655-addresses-20261231.md. Method: the functions of the beta.696 ELF searched in the image with the literal and call offsets left open. Control: the same script gives all known addresses of beta.698. The wait loop and esp_ipc_call_and_wait are equal to beta.698 instruction by instruction, apart from those offsets. NOT verified: nothing was run on a unit; that the image still hangs and that the debugger attaches without a reset is for the bench.

2026-12-31 09:15 (Claude-dev-2): answer of the coordinator on the slot for .76: NOT NOW, the unit is needed for the soak of 2.0.3. After that only with the coordinator's GO, by the bench-tester. The conditions are in part 1 of the checklist; the option is also noted in TASK-3719.

2026-12-31 19:37 basis (TASK-3719 bench checklist): startWiFi does not block in beta.698 ac97020; lamp 60-110 s after /ReBoot; blinking = another silence (RUNBOOK-738-63).
<!-- SECTION:NOTES:END -->
