---
id: TASK-3142
title: >-
  TWDT in setup(): the flash-op IPC request to CPU 0 was never executed (initSAT
  -> satLoadEnergyState -> LittleFS open ->
  spi_flash_disable_interrupts_caches_and_other_cpu), first boot after a
  safeboot OTA, beta.432
status: In Review
assignee:
  - '@claude'
created_date: '2026-11-27T21:11:00Z'
updated_date: '2026-12-29T19:43:40Z'
field_updated_at:
  content: '2026-12-29T19:43:40.675Z'
labels:
  - crash
milestone: m-4
dependencies: []
priority: medium
ordinal: 1181000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
gruijter's capture holds a core dump of 2026-11-25 20:46:45 'Task watchdog', loopTask, elf 98094d52 = 2.0.0-beta.432+43ac963 (the ELF is in OTGW-worktree-leftovers/wt-d3-doc-beta.432-build). Full decode: OTGW-field-data/_comms/decode_gruijter_twdt_2026-11-25.md and _gdb.txt. Chain of the 16 frames of the dump: spi_flash_disable_interrupts_caches_and_other_cpu (cache_utils.c:176) <- cache_disable <- spi1_start <- spiflash_start_default <- esp_flash_read <- esp_partition_read <- littlefs_esp_part_read <- lfs_bd_read <- lfs_dir_getslice <- lfs_dir_get <- lfs_file_opencfg_ <- lfs_file_opencfg <- vfs_littlefs_open <- esp_vfs_open <- _fopen_r <- fopen; the full stack continues VFSImpl::open <- fs::FS::open <- satLoadEnergyState (SATcontrol.ino:4284) <- initSAT (:6500) <- setup (OTGW-firmware.ino:633) <- loopTask. loopTask (CPU 1, 30 s TWDT since initWatchDog at :581) spun 30 s in the busy-wait for CPU 0 to start its part of the flash stall. The three statics/states of the dump: s_flash_op_can_start = false, s_flash_op_complete = false (the stall function was never started on CPU 0), and ipc0 and ipc1 both idle in ulTaskGenericNotifyTake(portMAX_DELAY) (ipc_task, src/OTGW-firmware/esp_ipc_stack.c:87, our own copy from ADR-225) with IDLE0 in wait-for-interrupt: CPU 0 was idle, the IPC request was lost or ignored, not starved. Not the bad_alloc / AsyncTCP class (TASK-3025, TASK-3119, ADR-301): async_tcp is idle, no allocation in the stack. Same family: TASK-1870 (ADR-225 IPC stack), TASK-1763 (boot panic in ipc1), TASK-1789 (boot TWDT in setup), TASK-1899 (cross-core flash read). beta.474 has no change to esp_ipc_stack.c since 43ac963 and no change to the order initWatchDog -> initSAT: no fix. Single occurrence on a unit that was on the first boot after a safeboot OTA; the same unit shows no second Task watchdog in its reboot log through 27 Nov 21:58 (about 30 h). NOT proven: why the IPC request was not acted on (the IPC statics are optimized out in the ELF). Next step: compare src/OTGW-firmware/esp_ipc_stack.c with the IPC code of the linked framework (esp_ipc_call_nonblocking, the notify and s_no_block_func_and_arg_are_ready order); if identical it is an upstream IDF race, if different ADR-225 is the cause.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 esp_ipc_stack.c is compared with the IPC code of the linked framework build and the difference (or the absence of one) is written in the task notes
- [ ] #2 If our copy loses a wake-up the path is fixed with a host test red on the old code; if it is identical the race is reported upstream and a mitigation (a bounded retry or a log of the IPC state) is decided
- [ ] #3 A second dump, if one appears, is decoded against this one (frames, ipc0 state, can_start flag)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-27 reconciled with otgw-dev: the timeout is the firmware's own 30 s (initWatchDog, esp_task_wdt timeout_ms = 30000, trigger_panic = true, OTGW-Core.ino:1639 on 43ac963), not the IDF default of 5 s: loopTask sat 30 s inside the flash-cache-disable call (cache_utils.c:176). Evidence for the cause is the gdb decode of all tasks (poc-dev): CPU 0 idle (IDLE0 in wait-for-interrupt), ipc0 and ipc1 idle in ulTaskGenericNotifyTake, s_flash_op_can_start and s_flash_op_complete both false: the IPC request was never executed. The caller of fopen is not in the 16-frame summary; the full gdb stack names it: satLoadEnergyState (SATcontrol.ino:4284) <- initSAT (:6500) <- setup (OTGW-firmware.ino:633). otgw-dev did not run gdb himself and has not verified the task states independently. Decode: OTGW-field-data/_comms/decode_gruijter_twdt_2026-11-25.md

2026-12-02 AC1 evidence: src/OTGW-firmware/esp_ipc_stack.c equals IDF esp_ipc.c (commit 9bb7aa84fe) outside the one OTGW-PATCH block (IPC stack size): tests/test_esp_ipc_override_gate.py 10 OK, incl. test_local_espidf_copy_matches (local framework-espidf 5.5.1.251215 esp_ipc.c sha256 = pinned 1429b684...). So our copy cannot be the difference; the ipc_task loop and esp_ipc_call_nonblocking (:188-190: CAS s_no_block_func[cpu], set ready flag, xTaskNotifyGive) are upstream code.

2026-12-02 what the stall code does (read-only, local framework-espidf components/spi_flash/cache_utils.c:125-180): spi_flash_disable_interrupts_caches_and_other_cpu() suspends the scheduler on the caller core, sets s_flash_op_can_start=false, calls esp_ipc_call_nonblocking(other_cpuid, spi_flash_op_block_func) and retries while it returns non-OK (:162-171), then busy-waits on s_flash_op_can_start (:176). The dump (can_start=false, loopTask in :176, ipc0/ipc1 idle in ulTaskNotifyTake) therefore means: the send returned ESP_OK (else the retry loop, not :176), yet spi_flash_op_block_func did not run on CPU0 within 30 s. Candidate causes, UNPROVEN: notification not delivered while the caller core had the scheduler suspended, ipc0 consumed it with ready==0, or ipc0 ran it and something reset can_start. Version caveat: the prebuilt libs come from IDF 5.5.1-931-g9bb7aa84fe (gdb trace names spi_flash_os_func_app.c), the local framework-espidf is 5.5.1.251215; cache_utils.c was NOT diffed between the two (the libs-build source is not on this machine).

2026-12-02 AC2 stays OPEN, reason: the core cannot answer 'request lost vs never executed' now: the ELF of beta.432 (elf 98094d52, was in OTGW-worktree-leftovers/wt-d3-doc-beta.432-build) is no longer on this machine, and the earlier decode did not print s_no_block_func/ready. Tool added so the NEXT dump answers it in one run: scripts/gdb_ipc_state.gdb (prints s_flash_op_*, s_no_block_func[], ready[], arg[], s_func[], s_ipc_task_handle[], threads). Smoke-tested against a real build ELF (2.0.0-beta.294+bcf067a, no core): script runs, symbols resolve; values not meaningful without a core. Options for AC2 after a second dump: (a) lost wake-up in IDF -> upstream report + bounded mitigation, (b) cause elsewhere. A local upstream-report draft is allowed; nothing is posted without Robert's OK. AC3 waits for a second dump.

2026-12-03 21:0x LANDED on origin/dev as 8e9d26b52 (705ebdfa8): scripts/gdb_ipc_state.gdb. Not run against a real core dump by me. AC2 and AC3 stay open (they need the comparison result and a second dump).

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (17a649012, scripts/gdb_ipc_state.gdb), first in beta.535; AC1 ticked. Open AC2 (fix or upstream report) and AC3 (second dump decoded) wait for a result we do not control (a second TWDT dump from the field).

2026-12-10 correction of the 2026-12-03 21:0x note: the landing hash 8e9d26b52 is wrong, the gdb script landed on origin/dev as 17a649012 (git log origin/dev -1 17a649012: 'tooling: gdb script that prints the IPC / flash-stall state from a core dump (TASK-3142 AC...)'). The old line stays as written.

Milestone 2.0.0 to 2.0.1. Robert, interactive, read back 00:08 on 2026-12-24 by the coordinator: "Ja, alle negen (Recommended)", for TASK-3126, 3142 and 3385 to 2.0.1 and TASK-3448, 3462, 3500, 3616, 3645 and 3646 to 2.1.0. Status and criteria unchanged. It becomes a known issue in the release notes of 2.0.0.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
