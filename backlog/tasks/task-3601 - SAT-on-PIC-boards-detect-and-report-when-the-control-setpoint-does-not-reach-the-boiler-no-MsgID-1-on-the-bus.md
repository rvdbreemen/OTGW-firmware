---
id: TASK-3601
title: >-
  SAT on PIC boards: detect and report when the control setpoint does not reach
  the boiler (no MsgID 1 on the bus)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-19T21:16:48Z'
updated_date: '2026-12-26T13:08:51Z'
field_updated_at:
  content: '2026-12-26T13:08:51.009Z'
labels:
  - sat pic diagnostics
dependencies: []
priority: high
ordinal: 3598000
workflow_history:
  - at: '2026-12-25T15:36:24Z'
    checked: {ac: [3, 5]}
  - at: '2026-12-26T13:08:51Z'
    checked: {ac: [2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a PIC board SAT cannot tell whether its CS= reaches the boiler: the PIC acknowledges CS= on the serial link (CS: 80.00) also when the thermostat sends no MsgID 1 and nothing is substituted (TASK-3600). Detect it from the bus: stamp the time of every R or B MsgID 1 frame in processOT (OTGW-Core.ino near the ADR-118 override capture, :3043-3058); while SAT is active with CH=1 and a CS of 8 C or more, no such frame for 120 s raises a warning state. Same check for MsgID 14 (MM=). PIC boards only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test cut from the real source shows the warning set after 120 s without an R or B MsgID 1 frame while SAT holds CH=1 and CS>=8, and cleared by the next such frame
- [x] #2 The same test shows no warning on OT-Direct, with SAT off, with CH=0, or with CS below 8
- [x] #3 The warning is visible in the SAT status (REST /api/v2/sat and MQTT), in the web UI SAT panel, and as one telnet line per change
- [x] #4 Replay of a capture in which the thermostat stops sending MsgID 1 sets the warning; a capture with regular MsgID 1 does not
- [x] #5 The duration without delivery reaches remote telemetry as a SATCSND debug line (on each change and every 60 s while it holds), recorded like SATTUNEH; the SATTICK format stays unchanged because the recorder matches it verbatim (RemoteTelemetryDevice.h:596)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-20 (beta.674, build OTGW-firmware-esp32-combo-2.0.0-beta.674+09f696e-flash.zip, exit 0). AC1: tests/test_sat_cs_delivery.py compiles satCsNotDeliveredDecide from SATcontrol.ino between its begin/end markers: red on the old code (markers missing, Wiring 4 FAIL + errors), green on the fix (14 tests OK, 1 skipped without OTGW_CS_TIMELINE). AC4: local replay of remote telemetry timelines through the real function (data kept local, not committed): the GH 709 unit warns in every PWM ON phase after the thermostat stopped sending MsgID 1, 120 s after the last frame, and not in the window in which MsgID 1 was present; first runs of 9 other units (about 218,000 watched seconds) give 0 warnings; replay mismatches 0. One false episode came from a recording gap (no frames and no ticks), fixed in the replay generator, not in the firmware. AC2: the gates are checked only by a source check (Wiring.test_gates_match_pm25), not executed: open. AC3 and AC5: need a bench run (REST, MQTT, web UI hint, SATCSND telnet line and its recording): open. Suite: every test turned red by this change was fixed (stubs in 9 test files plus 2 host tests; the TASK-3601 block moved after satOnThermostatSetpoint() so it stays outside the test_sat_push_setpoint slice). Remaining red tests are red on a clean HEAD worktree as well, or need sh/dirname, or depend on the stale other-projects copy in the main tree. python evaluate.py --quick: 107 passed, 0 failed.

Landed on origin/dev as abcaca7cf (beta.674), pushed 2026-12-20 00:07 on Robert's "push naar origin/dev". Open: AC2 gates executed, AC3 live REST/MQTT/UI/telnet, AC5 SATCSND in the recording; need a bench run via the coordinator.

2026-12-22 otgw-docs: reply posted on GitHub #709, https://github.com/rvdbreemen/OTGW-firmware/issues/709#issuecomment-7943883612 (2026-12-22T08:44:18Z), Robert "A. Ja, zoals het er staat (Recommended)" (interactive 09:41). It asks JacobLotz for one heating session of an hour or more on 2.0.0-beta.706 with remote telemetry on, whether the warning line appeared, and the OpenTherm setting of the thermostat.

2026-12-25 otgw-docs, evidence opened and read back. Both by otgw-bench-63 on an Original OTGW with S3 module, 2.0.0-beta.883+240132f, 2026-12-25 16:26 to 16:34 (two lines in the ledger of that build; raw output in OTGW-field-data/bench-63/3601ac35/). Setup: the built-in replay, SAT simulation off for the test only, one made-up outside temperature over the test broker. No SAT command reached the PIC.
#3: 120 s after SAT began to hold CH=1 and a flow setpoint of 33.9, the warning was true in GET /api/v2/sat and on MQTT (sat/cs_not_delivered), and visible on the SAT page. One telnet line at that change. After SAT simulation went on again it was off in all three places, with one telnet line.
#5: the local recording, made by the recorder that also feeds remote telemetry, holds the SATCSND lines at 120, 180 and 240 s and the line for "off". SATTICK lines are still recorded (10 in this run). Limit: the lines were not read back on the server.
Three earlier tries that day were invalid because of the test setup; the reasons are in criteria.md. Not shown: that a real MsgID 1 message ends the warning. #2 stays open: its cases were not run.

2026-12-26 otgw-docs, #2: Host test only. Not repeated on a unit. tests/test_sat_cs_delivery.py runs the real satCsDeliveryWatch() for 130 s without a MsgID 1 frame. It warns when everything is as it should be and at CS exactly 8.0, and gives no warning on OT-Direct, with SAT off, with CH=0 or with CS=7.9 (test_one_thing_different_never_warns). Run by otgw-docs, 2026-12-26 14:05 to 14:08, on the files of e6d0184ff (firmware 2.0.0-beta.944): 17 tests, OK, 1 skipped (the replay of a capture, that is #4). Then the wrong copies of the condition: eleven turn the test red. The one without hasOTCommandInterface() stays green as expected, because the check of isPICEnabled() already covers that case.
<!-- SECTION:NOTES:END -->
