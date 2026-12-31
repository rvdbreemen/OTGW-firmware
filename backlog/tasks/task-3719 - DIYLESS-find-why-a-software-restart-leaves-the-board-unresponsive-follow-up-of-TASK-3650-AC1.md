---
id: TASK-3719
title: >-
  DIYLESS: find why a software restart leaves the board unresponsive (follow-up
  of TASK-3650 AC1)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T18:23:34Z'
updated_date: '2026-12-31T19:39:00Z'
labels: []
milestone: 2.1.0
dependencies: []
ordinal: 3686000
field_updated_at:
  status: '2026-12-31T06:35:37.316Z'
  assignee: '2026-12-31T06:35:37.316Z'
  content: '2026-12-31T08:15:28.809Z'
workflow_history:
  - at: '2026-12-31T06:35:37Z'
    from: To Do
    status: In Progress
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3650 AC1, waived there by Robert on 2026-12-22 (interactive 19:20). The cause of GitHub #738 is not known. TASK-3709 (beta.743) only stops the gateway from restarting by itself on this board; a crash, a watchdog reset or the reset button can still leave it unresponsive. Also named here as the open safeboot hand-over gap of TASK-3650 AC4: the step to beta.743 from an older build can still be done over the web. Waits for the reporter log asked on GitHub #738.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Root cause of the stalled software restart on a DIYLESS board found and written down with file:line, separating facts from hypotheses
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone 2.0.1: Robert, typed at 20:05 on 2026-12-22, relayed by the coordinator, verbatim: "3. Ja taak 3719 naar 2.0.1".

2026-12-29 2.0.1 triage: GitHub issue #738 (https://github.com/rvdbreemen/OTGW-firmware/issues/738, software restart never completes on a DIYLESS rig, boardmode 4). This task (milestone 2.0.1) is the 2.0.1 mapping; TASK-3650 (2.1.0, In Progress) carries the wider restart-hang work.

2026-12-29 otgw-docs: for GitHub #738, TASK-3719 (2.0.1) carries the fix; TASK-3650 (2.1.0, In Progress) is the wider follow-up (restart hang, OTA/dead unit, safety).

2026-12-29 kept in 2.0.1 for now: investigate; fix if small, else move at triage (Robert 2026-12-29: 2.0.1 is a small, fast minor release).

2026-12-29 otgw-docs: moved out of 2.0.1 to 2.0.2 (moved out of 2.0.1 to keep it a minor, Robert 2026-12-29): investigated 2026-12-29 by otgw-dev-4, root cause NOT found, no small proven fix; next experiment is in TASK-3650; Robert wants 2.0.1 as a minor. Task stays open (To Do), AC1 (root cause) not met.

2026-12-29 otgw-dev-4 investigation facts (time-boxed, no root cause): doRestart() helperStuff.ino:1025 -> prepareForReboot() :931 -> delay(2000) -> platformRestart() :1063 = ESP.restart (platform_esp32.h:1081); the path never stops OT-Direct or parks the OT pins; g_rtcBoardHint (OTGW-firmware.ino:279-286) only distinguishes power-on vs soft-reset branch (earlyI2c = bootBoardModeHint()!=4 at :502; a soft reset skips probeProImu/0x26 disarm, :585-596 redoes it for non-DIYLESS only); the duty timer/RMT ISR stays active across reset, there is no shutdown hook. GitHub #738: every software restart hangs after the platformRestart line, cold power-on boots, no crashlog. TASK-3650 records hypotheses H1 early-boot hang and H2 IDF wifi shutdown stall; the reporter's serial-log request is unanswered. (path line numbers as reported by dev-4)

2026-12-31 07:35 otgw-dev-2: claimed on the order of the coordinator (Robert asked for work on GitHub #738). Time-boxed study, no hardware and no flash: read the evidence, among it the serial log the reporter posted on 2026-12-30, and work out the next safe experiment.

2026-12-31 otgw-dev-2, time-boxed study by reading only (code, logs, ESP-IDF 5.5.1 sources, the reporter's zip and serial log; nothing built, flashed or tested). Full page: OTGW-field-data/_comms/diyless-3719-restart-design-20261231.md. AC1 stays open: the cause is not proven.

FACTS. (1) The software reset completes and the bootloader starts our program: serial log of 2026-12-30 shows rst:0xc and entry 0x403c88b8, then nothing. This refutes a stall in the WiFi stop handler before the reset (H2 of TASK-3650) for that run. (2) The 9 s bootloader watchdog runs until the end of the IDF start-up (bootloader_init.c:79-92, startup_funcs.c:177-186) and gave no second rst line. (3) The board light stays solid green; our program starts the flashing at OTGW-firmware.ino:611. (4) Nothing watches the loop task on core 1 during setup() until initWatchDog() (OTGW-Core.ino:1753, :1887). (5) On DIYLESS a software restart skips the early I2C block, a power-on does not (OTGW-firmware.ino:502-517), so the missing I2C error at 79 ms is expected and says nothing about where it hangs.

INFERENCE. The hang is after the IDF start-up and before OTGW-firmware.ino:611, a task that blocks or spins on core 1. Assumes that both watchdogs work on this board and that USB output is not lost.

HYPOTHESIS, not proven: the skipped early I2C block matters, because the first flash access of setup() then has no I2C before it. TASK-1919 and TASK-3537 were silent hangs with an early flash access. Evidence against: the reporter saw safeboot, a separate program without the hint, stay silent too. Evidence for: beta.694 was running 4 minutes after the web update hand-over of 2026-12-21 13:32 UTC, so safeboot may have run. How that image went in is the first question to the reporter.

PROPOSED EXPERIMENT (stop the OT timer/RMT and park the OT pins before the restart): no evidence for it as a fix of the hang. The reset completes, OT-Direct starts at about 4 s, long after the hang, and .76 restarts normally with the same OT engine. It belongs to the boiler line question of TASK-3650 AC2, where the safe level is not measured.

NEXT. E1: bench .63, no DIYLESS board needed: board mode 1 versus 4, 5 software restarts each, USB serial log, beta.698 first and then dev. E2: marker build for the reporter, only if E1 does not reproduce it. G: safety net that does not need the cause: an RTC watchdog with a full reset around the first part of setup(), provable on the bench with a deliberate loop; needs its own task and a review by the architect.

2026-12-31 otgw-dev-2, addition after a second check. FACT: the 'pw NOT_FOUND' line at 828 ms of the power-on comes from safebootSyncNvs() at the end of readSettings() (beta.698 settingStuff.ino:924) and is missing after the restart, so the hang is before the end of readSettings(). HYPOTHESIS split in two: an early flash access without the I2C block before it hangs (mechanism), and the board hint in RTC memory causes that skip (trigger). A silent safeboot counts against the hint as the only trigger, not against the mechanism.

FIRST EXPERIMENT is now E0, on the board that fails, with settings only on v2.0.1 and the OpenTherm wire unplugged: (1) board DIYLESS, /ReBoot?force=1; (2) board Original OTGW saved, power not removed, /ReBoot?force=1. Step 1 hangs and step 2 comes back = the hint path is the trigger. Both hang = it is not. Read in code (settingStuff.ino:1287, FSexplorer.ino:894-895 in v2.0.1), not tried. E1 on .63 runs next to it; a start is good when '[combo] detect' appears after 'entry', else it is a hang.

2026-12-31 otgw-dev-2: the architect came independently to the same place of the hang, the same first hypothesis and the same bench test (OTGW-field-data/_comms/diyless-restart-early-boot-20261231.md). Agreed order: E1 on .63 first (boiler and thermostat off, someone there to remove the power), then E0 with the reporter, using Auto-detect in step 2.

2026-12-31 otgw-dev-2: bench instruction ready as a draft: OTGW-field-data/_comms/bench-request-3719/REQUEST.md. It waits for the GO of the coordinator (after the 2.0.3 soak, with someone there to remove the power). App image of beta.698 is present, sha256 c11e84dee198 equals the ledger line of 2026-12-21 13:50; nothing needs to be downloaded.

HYPOTHESIS 2 (H-state, ranked second by the architect and otgw-dev-2, not proven): something in the chip or on the shield survives the restart. For: a software restart does not reset the GPIO block (esp_system.h:76), and the reset list of ESP-IDF (system_internal.c:51-62) names no RMT and no timer group; 3.3 V was measured on the pin labelled 1 during the hang, unexplained and possibly a measuring error. Against: .76 also runs OT-Direct and restarts normally, on other pins and without the shields; and RMT is put into reset at the next start. Stopping the OT timer/RMT and parking the pins would test only this hypothesis, so it is not built before the result of .63. Neither hypothesis explains a safeboot that stays silent after a real power cut; if that cut was real, safeboot has its own fault on that unit.

2026-12-31, lead for the mechanism, not proven: setup() runs on core 1, and a flash operation from there waits for core 0 in a loop without a time limit (ESP-IDF 5.5.1 spi_flash/cache_utils.c:176). Nothing watches core 1 at that point, so a core 0 that does not answer gives a silent hang. The architect read the same lines and agrees that it fits. Open: why core 0 would not answer.

In the image of beta.698 that loop is at 0x40376405 to 0x4037640e. Found by its instructions and checked against beta.696, which has symbols: both functions are equal except for the addresses they refer to. So the program counters of a hanging board can prove or refute this lead. The bench instruction for .63 (OTGW-field-data/_comms/bench-request-3719/) now has a debugger step for that, with a read script. The script ran only offline with stand-in commands; whether connecting leaves the board running must first be tried on the healthy unit.

Correction: .63 has no external watchdog 0x26 that answers (TASK-1904), so that watchdog plays no part in the test on .63. The safety net is now TASK-3994.

2026-12-31 08:47: trial on .63 prepared, not started (waits for the GO of OMP-Coordinator, after the 2.0.3 soak). The runner of the bench-tester was read twice. First version: a hang that ended with a reset was counted as a good start (shown with made-up log lines). The version of 08:41 judges seven made-up logs correctly. Four points are still open there: a hang that ended with a reset asks for a power cut that is not checked, the dry run waits too short, a failed board mode setting is not counted, and the version is not checked before the settings go back.

Debugger step: the resume target in hangread.tcl is now always core 0, and the addresses of the helper-task variables of our own esp_ipc copy (ADR-225) in beta.698 are in the bench request. They were read from the beta.698 image through the same functions as in beta.696, which has symbols. Tested with stand-in commands only, not on a board.

2026-12-31 09:15 (Claude-dev-2): option next to the trial on .63, proposed by Claude-architect: read a hang that we saw on our own unit. The image beta.655+5606f94 did not come up on .76 on 2026-12-18 (n=1). Decision of the coordinator: NOT NOW, .76 is needed for the soak of 2.0.3. After that only with the GO of the coordinator, by the bench-tester, with a tested way back and somebody at the power, and with the settings and the filesystem saved first. Steps: field data, _comms/task-3994-checklist-20261231.md part 1; addresses for the debugger: _comms/task-3994-beta655-addresses-20261231.md. It shows a mechanism on another module, not the cause on the board of the reporter, so AC 1 stays open.

2026-12-31 19:37 OMP-bench-tester corrected the checklist on 2 points: startWiFi does not block in beta.698 ac97020 (WiFi failure does not stop '[combo] detect'); note the lamp 60-110 s after /ReBoot before the debugger, not right before a power cut; blinking = another silence, not WiFi wait. RUNBOOK-738-63 updated; nothing flashed; run waits for 2.0.4+soak+coordinator GO.
<!-- SECTION:NOTES:END -->
