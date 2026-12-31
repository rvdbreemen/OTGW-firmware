---
id: TASK-3950
title: >-
  USB-serial floods with '__digitalWrite(): IO 11 is not set as GPIO' (~300
  lines/s) on LOLIN S3 Mini + DIYLESS Master shield, boardmode 4 (GH #754)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-30T12:16:00Z'
updated_date: '2026-12-31T06:34:00Z'
labels:
  - bug
milestone: m-4
dependencies: []
references:
  - 'https://github.com/rvdbreemen/OTGW-firmware/issues/754'
priority: medium
field_updated_at:
  content: '2026-12-30T17:50:06.437Z'
  status: '2026-12-30T17:50:06.437Z'
workflow_history:
  - at: '2026-12-30T16:50:52Z'
    checked: {ac: [2]}
  - at: '2026-12-30T17:50:06Z'
    from: In Progress
    status: In Review
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Crash-Evans report on v2.0.1+758d44b (LOLIN S3 Mini + DIYLESS Master shield, boardmode 4 master-only; BlueFlame acknowledged with comment 8220277908). GH #754: the USB-serial output fills with '__digitalWrite(): IO 11 is not set as GPIO' at about 300 lines/s, starting 112 s after boot; not present in beta.698. The gateway keeps working. Suspected: GPIO 11 is configured as the DIYLESS slave output in boards.h (verify in the code). Source: https://github.com/rvdbreemen/OTGW-firmware/issues/754
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Reproduce or explain the '__digitalWrite(): IO 11 is not set as GPIO' line rate on a boardmode 4 build (code path or bench unit).
- [x] #2 The GPIO 11 output is not driven on a board configuration where it is not a GPIO (DIYLESS slave output on boardmode 4), or the board mode selection no longer enables it.
- [x] #3 A test or code check proves the old build logs the line and the fix does not; evaluate.py --quick green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 (Claude-dev-2, lane/claude-3950). Cause of the "IO 11 is not set as GPIO" lines (GitHub #754), shown on the host with the real OpenTherm library.

Still open for AC2: the same step with the build of this change (2.0.2-beta.10).

In master mode with OTDenableslave off at boot, initOTDirect() never opens the thermostat port. loopOTDirect() calls otSlave.process() on every pass. The library takes a port that was never opened for a broken reception, because there is no last edge, and puts it on "ready". otdCloseThermostatPort() (TASK-1728, first in beta.815) closes a port that is ready, so it closes this one on every pass. Each close writes the output pin, and the Arduino core answers a write to a pin that was never set as an output with an error line. Hence one line per pass of the loop, and none in beta.698.

By the code this is not special to the DIYLESS board: an OTGW32 with the same two settings does the same on its own output pin (GPIO 7). Seen on a unit in bench step 1, below. The board mode is not the cause.

Fix: OTDSlaveLine::process() and end() do nothing on a closed port. tests/test_otd_closed_port_3950.py runs the real library: the old class gives 1000 error lines in 1000 passes, the new class 0; a port that is closed later is closed once, where the old class closed it 1000 times and reported 999 false invalid frames. The test of TASK-1728 did not see this, because its fake library said that a closed port is not ready. The library itself has the flaw; it is not changed here (candidate for our fork).

Correction to the description: the issue does not say that the lines start 112 s after boot. The reporter stopped the log at about 112 s and the lines were still coming.

Order on the bench: run this before TASK-3799 (ADR-389) lands. That task leaves the error lines of the Arduino core out of the image, so afterwards their absence proves nothing. Bench request: OTGW-field-data/_comms/bench-request-3950/REQUEST.md.

Not verified: whether the lines cost OpenTherm timing.

Tests of 2026-12-30 on this change: test_otd_closed_port_3950 5 OK, and nine OT-Direct files that use the same class or port, all passed: late_thermostat_1728 (38 tests), master_dial_3571 (16), mode_live_apply (9), master_line_stale_delay (7), diyless_pinmap (7), slave_reply_gate (6), board_cap_ot_tx_rmt (6), gw_same_mode (4), ot_timing_stats_3522. evaluate.py --quick: 0 failed. The full set of 127 affected test files has not run; it belongs before the push.

2026-12-30 15:22, bench step 1 (OMP-bench-tester, unit .76, OTGW32, 2.0.1+758d44b, otdmode 3 with otdenableslave false, no thermostat): the fault is there too. 6847 lines "IO 7 is not set as GPIO" in the first 60 s after boot, the first at 10.5 s, 77 to 148 lines per second. Read back in the raw log by Claude-dev-2: every IO line in both captures names pin 7, no other pin. So the cause is not the board mode of the DIYLESS shield, and the bench can prove the fix on an OTGW32. hd_max_loop_gap_ms stayed at 50 to 52. Evidence: OTGW-field-data/bench-3950-2.0.1-758d44b/ (usb-3950-step1b.log, step1b-summary.json).

2026-12-30 17:00, Claude-dev-2: the fix is in lane/claude-3950 as 2.0.2-beta.10 (reserved), rebased on the newest dev, not pushed. Last test run at 16:13 on the same source: test_otd_closed_port_3950 5 OK, evaluate.py --quick 115 passed and 0 failed. Not verified: the build, bench step 2 and the full set of affected tests. Next step: the build slot of OMP-Coordinator, the five tests again just before it, then bench step 2 on .76 with that build (AC2). Only after that TASK-3799.

Bench 2026-12-30 on 2.0.2-beta.10+025e373, unit .76 (OTGW32, no PSRAM), otdmode 3 (master), otdenableslave false. Step 1 on 2.0.1+758d44b: 6847 lines 'IO 7 is not set as GPIO' in 60 s. Step 2 on beta.10, after a restart: 0 lines in 64 s, while the same log shows 12 other error lines of the Arduino core, so the fault could have been seen. Step 3, otdenableslave true and then false without a restart: 0 lines in 60 s; that window holds no lines at all, so its control is step 2 on the same port and build. Settings restored, 179 keys, 0 differences. Raw logs: OTGW-field-data/bench-202-beta.10/usb-3950-step2.log and usb-3950-step3.log.

Limits. AC2 is proven on the OTGW32 with GPIO 7, not on a DIYLESS board with GPIO 11: it is the same class and the pin is only a constructor argument (otdBindLinePins), but nobody ran it on that board. The reporter of GitHub #754 can confirm it with a public build. Step 4 (gateway mode with a thermostat) is NOT tested on hardware: there is no thermostat or replay on .74 or .76. What covers it: the host test opens the port again with the real OpenTherm library and still hears a frame, and in that library only end() sets the closed state.

hd_max_loop_gap_ms on .76: 311 after the restart of step 2 and 552 after the mode change of step 3 on beta.10; 202 on beta.7 before the flash, 54 after the restore on beta.10. No relation with this fix is visible; the value is the maximum since boot.

Soak on .63 with 2.0.2-beta.10+025e373, 60 minutes, 2026-12-30 17:36:04 to 18:36:02: 238 samples, 238 good, one boot (365), health UP and MQTT connected in every sample, free heap 67044 to 74540 B, largest block 31732 B the whole time. Raw data read by Claude-dev-2: OTGW-field-data/bench-202-beta.10/soak60-63.jsonl.

Step 4 of the bench request (a unit as gateway with a thermostat on the port) is NOT tested. Robert chose Q7 = A in DM 1587883635376263340: 2.0.2 may go with the note 'not tested'; passed on by OMP-Coordinator at 18:23, Claude-dev-2 did not read the DM itself. Risk that stays: on an OTGW32 with a thermostat the opened port is only proven by the host test and by reading the code. The DIYLESS board of GH #754 (GPIO 11) was not on the bench either; .76 showed the same fault on its own closed port. Follow-up task: none.

In Review: all criteria have evidence, the field signal is still missing. Done after the reporter of GH #754 confirms on the published 2.0.2 that the lines are gone, or after telemetry of such a board shows it.

2026-12-31 06:33 Robert (DM 1588082258848387136, 07:37 local): (A) BlueFlame asks Crash-Evans via issue #754/#738 + Discord for a 2.0.2 confirmation (#754) and loginformation (#738); (B) then the team continues; issues are updated with status; TASK-3719 is assigned to Claude-dev-2 for timeboxed research/next safe experiment.
<!-- SECTION:NOTES:END -->
