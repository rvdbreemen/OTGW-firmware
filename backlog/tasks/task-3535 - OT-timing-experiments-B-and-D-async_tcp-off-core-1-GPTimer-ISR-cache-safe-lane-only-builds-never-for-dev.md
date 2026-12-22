---
id: TASK-3535
title: >-
  OT timing experiments B and D: async_tcp off core 1, GPTimer ISR cache safe
  (lane-only builds, never for dev)
status: To Do
assignee: []
created_date: '2026-12-18T01:30:56Z'
updated_date: '2026-12-22T12:06:38Z'
labels:
  - ot-timing
  - experiment
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1455000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-18 (via coordinator): implement improvements around OT timing, compare with OT Thing. Analyst ranking in OTGW-field-data/_comms/ot_thing_vs_otgw32_timing_2026-12-18.md section 7.4: our only config difference to OT Thing is async_tcp pinned to core 1 (platformio.ini:71); the GPTimer ISR is not cache safe (CONFIG_GPTIMER_ISR_CACHE_SAFE off). Two EXPERIMENT builds, platformio/sdkconfig level, no library change, lane commits only, never pushed to dev or public: B = async_tcp not pinned (default core) ; D = custom_sdkconfig with CONFIG_GPTIMER_ISR_CACHE_SAFE. Each = one build, one 20 minute bench run with the TASK-3522 hook on, compared to the baseline histogram. intr_priority 3 and the IRAM register write are in the OpenTherm library (a submodule): draft patch file only, no submodule edit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Plan to the coordinator before any build: exact flag changes for B and D, what the bench must watch (task watchdog resets and loop gap for B per ADR-144; IRAM size and cache-safe callback requirements for D), comparison method
- [ ] #2 Experiment B built from a lane-only commit (async_tcp not pinned to core 1), baseline vs B histogram from a 20 minute bench run with the hook on, task watchdog resets and loop gap reported
- [ ] #3 Experiment D built from a lane-only commit (CONFIG_GPTIMER_ISR_CACHE_SAFE through custom_sdkconfig, everything it needs in IRAM), baseline vs D histogram from a 20 minute bench run with the hook on, IRAM and RAM cost reported
- [ ] #4 Draft patch file for intr_priority 3 and the IRAM register write in the OpenTherm library written into the task notes, submodule untouched
- [ ] #5 Nothing of B or D reaches origin/dev or a public beta; the result and a recommendation per experiment are in the task notes with the run evidence
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-18 PLAN (nothing built, nothing pushed; plan goes to the coordinator before any build). Source: OTGW-field-data/_comms/ot_thing_vs_otgw32_timing_2026-12-18.md section 7 (analyst). Both experiments are lane-only commits on a separate lane off lane/task-3521 (after 3521/3522 are built and the baseline histogram exists), never pushed to dev, never in a public beta; each = one build slot + one 20 minute bench run with the 3522 hook on, compared to the baseline, 3 runs preferred by the analyst, 1 run is what the coordinator asked.

EXPERIMENT B (async_tcp not pinned): platformio.ini:71 remove -DCONFIG_ASYNC_TCP_RUNNING_CORE=1 in a new env [env:esp32-combo-expB] extends = env:esp32-combo, build_flags = ${env:esp32-combo.build_flags} plus -UCONFIG_ASYNC_TCP_RUNNING_CORE (a -U after the inherited -D; to be checked on the build line that the final flag set has no RUNNING_CORE, else the library default -1 'any core' does not apply). The library default is -1 = any available core (AsyncTCP 3.4.10 AsyncTCP.h:37 per the analyst). ADR-144 history (platformio.ini:66-71 comment): a core-0 experiment was rejected for a task-watchdog reset in serializeJson, fixed later in restSendJson, so the bench must watch task-watchdog resets, bootcount, crashlog and the loop gap watermark (should stay under 1000 ms) in the 20 minute run, with the web UI and the b642 poller as load. Risk: a TWDT reset reboots the unit and resets the RAM counters; a reset in the run voids it and is itself the finding. Code change: none outside platformio.ini.

EXPERIMENT D (TX timer ISR cache safe). FINDING that changes the scope: setting CONFIG_GPTIMER_ISR_CACHE_SAFE alone is NOT safe. The library TX ISR (OpenTherm.cpp:198-228) calls setActiveState/setIdleState = digitalWrite (flash resident, perimanGetPinBus), gptimer_stop (IRAM only with CONFIG_GPTIMER_CTRL_FUNC_IN_IRAM, off today) and micros() (flash wrapper; the library calls it on EVERY edge at :225, not once per frame as I said earlier, so our extra micros() in the hook is the second one per edge). With cache-safe ON the gptimer interrupt then also runs while the flash cache is off (LittleFS write, OTA), and the first flash-resident call inside it is a cache-access fault: the unit panics at the first filesystem write. So D needs, in addition to the sdkconfig lines CONFIG_GPTIMER_ISR_CACHE_SAFE=y and CONFIG_GPTIMER_CTRL_FUNC_IN_IRAM=y (new env [env:esp32-combo-expD] extends env:esp32-combo with custom_sdkconfig as in esp32-combo-trim, platformio.ini:334-349; the IDF rebuilds from source for that, measured cost of the trim env not known to me), a cache-safe TX callback. Without a library change that is possible only by REPLACING the library callback: in the lane-only subclass OTDTimedLine a flag-gated (-DOTT_EXP_CACHE_SAFE_TX) static IRAM_ATTR callback that reproduces the 30 lines of onTxTimer (protected members txBuffer, txIndex, txStatus, isSlave, alwaysReceive, outPin, txIdleLevel, requestTimestamp are reachable from the subclass) with a register write for the pin instead of digitalWrite (gpio_ll_set_level(&GPIO, pin, level), IRAM inline in IDF 5.5, to be confirmed on the build) and esp_timer_get_time() instead of micros() (ESP_TIMER_IN_IRAM=y per the review). RX side (shared GPIO interrupt, handleInterrupt) is NOT made cache safe in D: RX edges still wait during a cache-off window, so D tests the TX hypothesis only. Risk: a copy of library logic that can drift from the submodule (acceptable for a lane experiment, never for dev), and a mistake in the copy changes frames on the line: the host test compares the copy against the library function on every txBuffer length; IRAM cost to be read on the build map.

Comparison and watch list: baseline = 3522 histogram, hook on, same unit (.76), same boiler simulator, 20 minutes; compare dev_p50/p99/max and bin tails of tx_boiler and tx_thermostat, relay_max, stalls, boiler_send_gap_max, and for B the loop gap watermark, bootcount and crashlog; for D additionally write a LittleFS file during the run (settings save) and check that no cache-access panic occurs and compare the tail during the write. Library-side candidates stay draft patch files only (no submodule edit): intr_priority 3 in gptimer_config_t (OpenTherm.cpp:61-65, allowed 1..3 per analyst gptimer_priv.h:53) and the IRAM register write (what D replaces by the subclass copy). The patch file goes into these notes as a diff text before any build. Not verified: everything above is from reading source and the analyst's note; nothing compiled.

2026-12-18 Coordinator approved the plan with conditions: B first (env expB, no code), D second (env expD, custom_sdkconfig + flag-gated OTDTimedLine callback copy, library untouched), library items stay diff text here. (1) both envs are lane-only experiment builds, never pushed to dev, never in a public beta; only this task file may go out, as a taskfile-only push. (2) D copies library ISR logic: the host test compares the copy against the library function (same txBuffer, same sequence of set-active/set-idle and the same end-of-frame state change), and the drift risk is stated: the copy follows OpenTherm.cpp:198-228 at submodule commit 51aa68e and silently diverges when the submodule moves; the copy is deleted with the experiment. (3) D can panic or bootloop on a cache-access violation: before any D flash the bench-tester needs a recovery path: the unit .76 must be USB-reachable, settings saved first (GET /api/v2/settings), and the safeboot rollback behaviour must be checked and written here by the bench-tester or me BEFORE the flash (I have not verified how safeboot treats a firmware that panics before it confirms itself: NOT KNOWN, so the USB path is the recovery until it is written down); a panic is itself a finding and its backtrace is read from the crashlog. D runs only after B and the baseline. (4) One build at a time: baseline 3521/3522 build first, then B, then D, the coordinator gives each slot. Nothing built.

(5) Placeholder for the numbers once the 3521/3522 baseline build exists: the hook-cost estimate of the AC4 statement is corrected as follows: the library already calls micros() on every TX edge (OpenTherm.cpp:225), so the hook adds a SECOND micros() per edge plus one call and one array increment; 0.1 to 0.5 % of the 500 us period is still a guess, not measured.

2026-12-22: this task file existed only in a local lane and is brought to dev unchanged by the agentic setup review (TASK-3684), so that it cannot get lost and its number stays taken. The code and evidence are still on the local branch lane/task-3521; the status above is the one of that lane and was not checked against dev.

2026-12-22, status checked and set to To Do. No result of experiment B or D was found in these notes, in OTGW-field-data/_comms or _builds, or on dev, so no criterion can be ticked. Is it still needed? Experiment B is open: platformio.ini:71 on dev still pins async_tcp to core 1. Experiment D has lost part of its reason: ADR-355 is on dev and boards with BOARD_CAP_OT_TX_RMT send with RMT, without a timer interrupt per edge; the GPTimer path is still in the library (1f283faa, OpenTherm.cpp:73-114) for the other board profiles. Whether that is worth the experiment is a choice for the coordinator with epic TASK-3622, not decided here.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
