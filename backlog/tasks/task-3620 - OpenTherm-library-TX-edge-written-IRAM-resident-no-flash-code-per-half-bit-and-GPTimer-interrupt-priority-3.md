---
id: TASK-3620
title: >-
  OpenTherm library: TX edge written IRAM-resident (no flash code per half bit)
  and GPTimer interrupt priority 3
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-20T20:03:00Z'
updated_date: '2026-12-25T13:29:47Z'
field_updated_at:
  content: '2026-12-25T13:29:47.821Z'
labels:
  - opentherm
  - performance
milestone: 2.0.0
dependencies:
  - TASK-3522
priority: high
ordinal: 3613000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The TX half-bit edges come from a GPTimer alarm interrupt (OpenTherm.cpp onTxTimer, IRAM) that calls setActiveState/setIdleState = digitalWrite and then micros(), both in flash in our framework (CONFIG_ARDUINO_ISR_IRAM off, so ARDUINO_ISR_ATTR is empty: esp32-hal-gpio.c:168, esp32-hal-misc.c:204). With a 16 KB instruction cache (CONFIG_ESP32S3_INSTRUCTION_CACHE_SIZE 0x4000) and a ~2.3 MB image, each edge can take a cache miss: the most likely reason our TX bit time spreads twice as much as OT-Thing's (25.9 vs 12.4 us, PIC firmware author's Test 2), since both run the same library and the same core (TASK-3522 notes, H4). Change in the OpenTherm submodule (rvdbreemen/opentherm_library), ESP32 GPTimer path only: write the output level with the force-inlined HAL register write (gpio_ll_set_level) in IRAM, take the ISR timestamp with esp_timer_get_time() (IRAM, CONFIG_ESP_TIMER_IN_IRAM), and allocate the GPTimer interrupt at priority 3 so level-1 interrupts on core 1 (USB CDC, GPIO, esp_timer) no longer delay an edge. Critical sections still mask it (they block up to level 3); flash writes still stall it (GPTimer ISR not IRAM-safe). Robert approved touching the submodule in this session (2026-12-20, interactive): 'ja voer je voorstel uit.'
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The disassembly of the built esp32-combo ELF shows that onTxTimer and the edge write it reaches make no call into flash (no call target in the 0x42xxxxxx instruction range) up to and including the GPIO write; the old build shows the digitalWrite call into flash (red on old, green on new)
- [ ] #2 The GPTimer is created with intr_priority 3 and begin() still succeeds (gptimer_new_timer returns ESP_OK on the bench); a failure falls back to the default priority instead of disabling OT TX
- [ ] #3 Host or bench evidence that the frame on the wire is unchanged: the same 68 half-bit levels in the same order (existing OT-Direct host tests green, and a bench capture or frame log with valid boiler responses)
- [ ] #4 Bench (bench-tester, OTGW32): TX timing measured before and after with the TASK-3522 histogram or the PIC author's instrument, 3 runs each, decision rule from the timing analysis (median std dev or p99 moves more than the run-to-run spread); result in the build ledger
- [x] #5 Library change committed in rvdbreemen/opentherm_library on its own branch, the firmware submodule pointer moved to it, prerelease bumped, esp32-combo builds, evaluate --quick no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC1 evidence (this session, disassembly with xtensa-esp32s3-elf-objdump of .pio/build/esp32-combo/firmware.elf). OLD (submodule 51aa68e): onTxTimer at 0x4037557c calls __digitalWrite (0x42097360, flash) and micros (0x420951cc, flash) on every edge, plus setIdleState (0x4202ce44, flash) and gptimer_stop at the frame end. NEW (e150abf): onTxTimer at 0x4037562c calls setActiveState 0x40375540 and setIdleState 0x403755d0 (both IRAM, no call inside: a single register write) and esp_timer_get_time 0x40377ea4 (IRAM, calls systimer_hal_get_counter_value 0x40388524, IRAM). Only gptimer_stop (0x421801d8, flash) remains, once per frame after the last edge has been written. Source gate tests/test_otd_tx_isr_iram_3620.py: 3 FAIL on 51aa68e, 3 OK on e150abf. The 8 host tests that read the OpenTherm library stay green.

State (2026-12-20): library commit e150abf is pushed to rvdbreemen/opentherm_library branch claude/tx-isr-iram-priority (parent 51aa68e, the commit the firmware pins). Moving the firmware's src/libraries/OpenTherm pointer was refused by the gitlink guard in .githooks/pre-commit (TASK-3460; push gate TASK-3592): a submodule pointer moves only in a coordinator commit with OTGW_GITLINK_ALLOW=1. Not bypassed; asked Robert whether to commit the pointer with that override or leave it to the coordinator. Ready for that commit: pointer to e150abf, prerelease bump, tests/test_otd_tx_isr_iram_3620.py (3 FAIL on 51aa68e, 3 OK on e150abf), then build and bench request. A local esp32-combo build with the submodule at e150abf succeeded (flash 95.6 %, RAM 44.5 %) and gave the AC1 disassembly; it was not a committed tree, so it is no bench artifact.

Robert, 2026-12-20 20:15 UTC (interactive): '2. Je mag bewust de gitlink-hook;bump en test overrullen. 3. Je mag de firmware pointer zetten.' Read as: commit the submodule pointer with OTGW_GITLINK_ALLOW=1 (gitlink guard TASK-3460 overridden for this one commit), together with the prerelease bump and the test. The bump hook itself is not bypassed.

AC5 evidence: firmware commit 3ec374d (pointer to e150abf, bump beta.691, test), pushed to claude/gallant-allen-euv97y. build.sh esp32-combo from the committed tree: build/OTGW-firmware-esp32-combo-2.0.0-beta.691+3ec374d-flash.zip, flash 95.6 % (2317271 B, +188 B against beta.690), RAM 44.5 % (unchanged). evaluate.py --quick 0 failed. Disassembly of this ELF repeats the AC1 result (per-edge calls only to 0x4037xxxx). Open for the bench-tester: AC2 (gptimer_new_timer at priority 3 succeeds on the unit, valid boiler responses), AC3 bench part (frame unchanged on the wire), AC4 (TX timing before/after, 3 runs, TASK-3522 histogram or the PIC author's instrument). Bench artifact: the zip above.

Part of epic TASK-3622 (bench handover, 2026-12-20): its plan gives the bench order and the builds to use for this task.

Architect note 2026-12-21 on ADR-355 (Accepted, spike first): ADR-355 Decision says an IRAM register write in onTxTimer() may make the RMT backend unnecessary if the jitter tail comes from flash cache misses, and that the TASK-3522 baseline histogram comes first. This task did that cheaper step before the baseline exists (3522 is To Do). No conflict with the ADR text; it is an ordering fact.

Consequence for the RMT spike gate: compare the TASK-3522 histogram on a build that includes this task (library e150abf). If the post-3620 histogram meets the 900 to 1150 us window with std dev below 5 us, ADR-355 is not needed and Robert may retire it through a superseding ADR. ADR-355 itself is not edited.

2026-12-21 (otgw-dev, found during TASK-3522, order of the coordinator): the host test tests/test_otd_master_line_stale_delay.py class LibraryLine could no longer compile the library since the pointer moved to e150abf: 'OpenTherm.cpp(13): fatal error C1083: Cannot open include file: esp_idf_version.h' (Ran 3 tests, FAILED errors=1 on origin/dev 9367dd8a6). The test's stub headers lacked esp_idf_version.h, esp_timer.h, hal/gpio_ll.h and soc/gpio_struct.h, and the stub gptimer_config_t lacked intr_priority. Stubs added in the test only (the pad write is a no-op, esp_timer_get_time() reads the same fake clock as micros()); no source change. After: Ran 7 tests OK, including test_old_pin_is_red (the former pin f7d8254 still shows the stall).

2026-12-20 23:04 UTC: rvdbreemen/opentherm_library master fast-forwarded 996d8fc..e150abf (git push e150abf:refs/heads/master, ls-remote confirms refs/heads/master = e150abfa5dcd71c4cf25a81017bc482105783379). No merge commit, no rewrite. The firmware gitlink on dev then pointed to a commit on library master. Robert's go, verbatim, in the cloud session in reply to the question naming the action and its target (merge claude/tx-isr-iram-priority e150abf into master of rvdbreemen/opentherm_library): 'Yes' (interactive, 23:04). The branch claude/tx-isr-iram-priority stays for now; it is fully contained in master. (Carried over from draft PR #736.)

2026-12-21 18:13: from TASK-3522 (beta.704, commit e698b8482) the gitlink points to 1f283fa on branch rmt-tx-adr355, not on master; library master stays e150abf. Fast-forwarding master to 1f283fa is a separate hard stop for Robert, not done.

2026-12-22 otgw-docs: to In Review. Code is on dev and in public beta.694 and beta.706. Open: AC2 (a readable proof whether interrupt priority 3 was granted or the fallback taken, or a waiver), AC3 (bench run with valid boiler responses) and AC4 (the before leg was dropped; the question to run it or waive it is with Robert).

Waiver AC4 (Robert, interactive 09:33): "A. Vervalt, RMT-taak erbij (Recommended)" for "TX timing measured before the change, 3 runs, and the before/after decision rule (option A: the measurement before lapses, the 3 runs after it stay)"

2026-12-22 otgw-dev: after AC4 the 3 runs after the change stay required. Open: AC2 (proof that the timer runs with priority 3, or its fallback) and AC3 (unchanged frame with valid boiler responses). RMT on DIYLESS is a separate task.

2026-12-25 otgw-docs, for #4: not ticked. The three runs of 2026-12-21 (build ledger 2.0.0-beta.694+0d40eb5) use the timer transmitter with this change: deviation 3.14, 2.94 and 3.01 us, largest delay 88, 80 and 65 us. The note of 2026-12-22, written later, still asks for three runs, and since beta.704 the OTGW32 sends with the RMT hardware. The developer or the coordinator says whether the runs of 2026-12-21 count.
<!-- SECTION:NOTES:END -->
