---
id: TASK-3652
title: >-
  device/info 503 on 3 of 7 Classic boots: replace the 8192 largest-block floor
  by the measured need, and log the largest block at boot
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T19:15:45Z'
updated_date: '2026-12-21T20:21:13Z'
labels:
  - bug
  - memory
  - rest
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3638000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench .63, beta.705+84239ef, 7 boots: 4 good (max_alloc 9716, 12788, 10228, 14836), 3 bad (device/info 503, max_alloc 7668: boots 3, 5, 6); 15 min soak in the 503 state otherwise clean. The handler refuses when platformMaxFreeBlock() < DEVICE_INFO_MIN_HEAP_BLOCK 8192 (restAPI.ino:3588, :3654). That floor predates the chunked emit (TASK-883). 7668 is a constant across builds and boards (likely the RTC FAST heap region), so on a bad boot every DRAM free block is smaller and the floor fails although the request needs much less. Coordinator decision 2026-12-21: 705 is not published as is; this fix is beta.706, TASK-3329 becomes 707.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The floor is derived from what device/info really allocates (largest single allocation and the allocations that must fit together), with file:line and a stated margin; 8192 is gone
- [x] #2 Host test red on the old floor (bench values: 7668 refused) and green on the new one; a mutant that drops a term of the floor goes red
- [x] #3 Boot samples of the largest block (before the WiFi connect, end of setup) are kept and readable after telnet or REST comes up, also on a boot where device/info answers 503
- [x] #4 Static RAM delta against the 705 baseline stated in bytes (check_static_ram.py), area tests by the grep rule, evaluate --quick, push_check
- [x] #5 Bench .63 (bench-tester): at least 6 boots, device/info 200 on every boot, boot samples read; .76 device/info 200
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
TASK-3652 plan (2026-12-21, otgw-dev). Commit beta.706 directly on a82c1503c (the 705 chain); the TASK-3329 commit 1d555bbb7 is re-applied on top as 707 (backup branch first, re-bump). 1) Floor: replace DEVICE_INFO_MIN_HEAP_BLOCK 8192 by a constexpr from the real allocations: sizeof(DeviceInfoSnap) + ASYNC_RESPONCE_BUFF_SIZE + 1024 margin = 3128 + 2872 + 1024 = 7024 B today. Rationale: the snapshot (not nothrow) and the send buffer must both fit even if no second block exists, so one block holding both is the conservative test; the 1024 B covers the shared_ptr control blocks, the closure, AsyncChunkedResponse 152 B and allocator headers (poisoning light). static_assert floor <= 7168 so a snapshot that grows past it fails the build instead of quietly bringing the 503 back on 7668 boots; static_assert floor >= sizeof(DeviceInfoSnap) + ASYNC_RESPONCE_BUFF_SIZE. 7668 passes with 644 B margin. 2) Host test: compiles the floor rule with the measured sizes, 7668 admitted, 7023 refused; red on the old 8192 (7668 refused); mutants (drop the buffer term, drop the margin) go red; text check that sendDeviceInfoV2 uses the new constant and 8192 is gone. 3) Boot samples: state.heapdiag gets bootBlkPreWifi and bootBlkSetupEnd (uint32, 8 B in BSS) set at the startWiFi call (OTGW-firmware.ino:444) and at the end of setup(); shown in /api/v2/debug/restgate (prerelease, no floor) and in device/info, and printed once as one telnet line when the first telnet client connects. 4) Gates: check_static_ram.py against the 705 baseline (expected +8 B bss, state it; raise baseline in the same commit with the reason, or say red), area tests by the grep rule, evaluate --quick, push_check. Not addressed: why some boots lay out DRAM without a block >= 7668 (TASK-3329 key M, 707).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-21 20:2x otgw-dev, measured need of device/info (705 elf, gdb sizeof). FACTS: sendDeviceInfoV2 (restAPI.ino:3652) allocates (1) the snapshot, std::make_shared<DeviceInfoSnap> (:3664), sizeof(DeviceInfoSnap) = 3128 B (it holds a full OTGWState copy, sizeof 2472), plus the shared_ptr control block; (2) restSendChunked (jsonChunked.h:116-131): std::make_shared<RestEmitFn> holding the closure (small) and the AsyncChunkedResponse (sizeof 152); (3) at the first send the response allocates its send buffer, new (std::nothrow) std::array<uint8_t, ASYNC_RESPONCE_BUFF_SIZE> (.pio ESPAsyncWebServer WebResponses.cpp:440), ASYNC_RESPONCE_BUFF_SIZE = CONFIG_LWIP_TCP_MSS*2 = 2872 (WebResponseImpl.h:27, sdkconfig MSS 1436); (4) lwIP pbufs for the segments (MSS-sized, internal). Largest single allocation: the snapshot, about 3.1 KB. Every one is under CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL 4096, so on a PSRAM board they are internal too. The snapshot make_shared is not nothrow: a failed allocation there is bad_alloc and terminate, which is why a floor is needed at all. The send buffer is nothrow (OOM just stalls the response). restgate on .63 good boot 7: device/info row n 3, dur_max 3 ms, rmax_n1_samples 0 (no free-dip sample for it).

hd_min_max_block vs hd_dip_max_block (coordinator question). FACTS: hd_min_max_block = state.heapdiag.iMinMaxBlock, the smallest largest-block seen by the 1 Hz sample sampleHeapWatermark (helperStuff.ino:766 in wt-rmt-int), reset by resetHeapWatermark (:816) and re-seeded (:848); a sub-second dip is invisible to it. hd_dip_max_block = iDipMaxBlock, written by sampleHeapDip every loop pass, only when free heap reaches a new low (:786-795): it is the largest block AT the moment of the lowest free heap, together with what was in flight then (hd_dip_rest, hd_dip_ws, pcbs). So on good boot 7: lowest free heap 16696 B with 1 REST and 1 WebSocket in flight, and at that instant the largest block was 7668 (the DRAM block was in use or split, the 7668 region left); the 1 Hz floor 14324 never saw that moment. INFERENCE: the bad boots are different: device/info at idle reads max_alloc 7668 with free 24692 (persistent, not a transient), so there the DRAM free space is split into blocks under 7668 for the whole boot, a layout fixed early. The transient dip on a good boot shows the same request can briefly push a good boot into the 7668 state too.

WebSocket accept (bench factor). FACTS from sizeof in the 705 elf: AsyncWebSocketClient 168 B, AsyncClient 196 B, AsyncWebServerRequest 356 B; the handshake and frames use malloc sized by the message (AsyncWebSocket.cpp:83, :518, :909 onward). No large block at accept. Not traced: the size of our first WS messages after connect (log backlog or state push); a burst of those could hold several KB for a moment.

2026-12-21 20:2x coordinator approval (plan as written, floor 7024, both static_asserts, ADR-300 second-request rule out of scope, baseline +8 B in the same commit, 706 on a82c1503c, 3329 re-applied as 707). Pass criterion for 706 set by the coordinator: on .63 every boot, good or bad, device/info 200, plus 20 back-to-back device/info reads on a BAD boot without a failed allocation or reset. The honest gap: the host test proves the rule and gdb proves the sizes; only that bench run proves the allocations succeed on a real 7668 boot.

ADR-300 second-request rule on a 7668 boot (stated plainly, also in the CHANGELOG line): REST_RULE_BNEED is 8192 (restGateDiag.h), so with a largest block of 7668 restEffectiveInflightCap admits one request at a time (restAPI.ino ~:120 'one request is always admitted', then restRuleVerdict gives RGR_BLOCK) and a second parallel request gets the short 503. restAdvertisedInflight then reports rest_max_inflight 1 in /api/v2/health (restAPI.ino:4124 comment: 'else 1'), and the web UI follows it: data/v2.js:2656-2657 setLimit(h.rest_max_inflight). Checked by reading code only; not run in a browser on a 7668 boot (bench item).

Implementation (uncommitted at writing): restGateDiag.h deviceInfoFloor()/deviceInfoAdmit() + DEVICE_INFO_FLOOR_MARGIN 1024, outside the prerelease guard; restAPI.ino DEVICE_INFO_MIN_HEAP_BLOCK constexpr after struct DeviceInfoSnap, #error if ASYNC_RESPONCE_BUFF_SIZE is missing, two static_asserts; handler uses deviceInfoAdmit. Boot samples iBootBlkPreWifi (bootStartWiFi, before startWiFi) and iBootBlkSetupEnd (after bootHeapPhase wait-mqtt): device/info hd_boot_blk_prewifi/_setupend, /api/v2/debug/restgate boot_blk_prewifi/_setupend, telnet banner 'Boot heap:' line. Note: the 8 B join OTGWState, so sizeof(DeviceInfoSnap) becomes 3136 and the floor 7032 in this build (still under the 7168 assert). Tests: tests/test_device_info_floor_3652.py Ran 7 OK; red on the 705 source (5 source problems: old define, formula, two asserts, handler); the old 8192 rule refuses 7668 in the same harness; mutants without the send-buffer term or the margin go red. test_boot_hw_before_wifi_3339 was red (host compile: its stub state had no heapdiag), stub extended with heapdiag.iBootBlkPreWifi and platformMaxFreeBlock, then Ran 4 OK. Other area tests OK: gpio_isr_early_install 5, health_no_fs_flash_ops 10, otd_pr_reports_pyotgw 15, rest_admission_rule 3, rest_advertised_inflight_3230 4, rest_cap_override 9, rest_force_starved_key 4, rest_fs_flags_loop 7, rest_gate_diag 10, rest_gate_liveness_3230 5, rest_lowheap_count 5, telnet_console_setting 10, wifi_link_record 15, espasyncws_parse_heap_floor 8, sat_status_floor 4.

2026-12-21 21:2x bench result (bench-tester ledger 2.0.0-beta.706+b190fb2.md, 20:54/20:58/21:15). .63 8 boots: device/info 200 on 8 of 8; 5 boots at max_alloc 7668 (below the old 8192, above the new 7032); on each 7668 boot 20 back-to-back reads = 100 of 100 HTTP 200, no reset, rest503 0; rest_max_inflight 1 on the 7668 boots, 4 otherwise. Boot samples identical on all 8 boots: prewifi 122868, setupend 23540 (banner, device/info and restgate agree). NEW FACT for the 7668 cause: the largest block at the end of setup() is 23540 on good AND bad boots, so the split to 7668 happens AFTER setup() returns, not during boot. 15 min soak on a 7668 boot: 17/17 device/info 200, no reset, min_free constant 9020. .76 (OTGW32): device/info 200 start and end, prewifi 118772 setupend 31732, settings diff empty, crashlog empty. Pushed 055793ca7..b190fb298 21:16, public as beta.706 (tag 08cfeaf27).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
device/info answered 503 on every call on boots where the largest free block is 7668 B (3 of 7 boots of beta.705 on .63): its floor was a fixed 8192 B. The floor is now derived from what the handler allocates, snapshot plus one send buffer plus 1024 B margin (deviceInfoFloor in restGateDiag.h; DEVICE_INFO_MIN_HEAP_BLOCK constexpr after struct DeviceInfoSnap in restAPI.ino, guarded by two static_asserts). AC1: floor = sizeof(DeviceInfoSnap) + ASYNC_RESPONCE_BUFF_SIZE (2 x MSS = 2872) + 1024; gdb on the 706 elf: sizeof 3136, floor 7032; 8192 removed. AC2: tests/test_device_info_floor_3652.py Ran 7 OK; old 8192 rule refuses 7668 (red), new admits 7668 and 7024, refuses 7023; mutants without the send-buffer term or margin red; 705 source fails the source check (5 problems). AC3: iBootBlkPreWifi / iBootBlkSetupEnd shown in device/info, /api/v2/debug/restgate and the telnet banner; bench read them on all 8 .63 boots (122868 / 23540) incl. 5 boots at 7668 and on .76; no 706 boot answered 503, so the 'readable on a 503 boot' case was shown through restgate and telnet on the 7668 boots. AC4: check_static_ram 706 vs 705 delta +0 (247111), 16 area-test files OK, evaluate --quick 0 failed, push_check OK. AC5 (bench-tester ledger 20:58/20:54/21:15): .63 device/info 200 on 8 of 8 boots, 100 of 100 reads on the 7668 boots, 15 min soak 17/17; .76 200. Not changed and stated in the CHANGELOG: on a 7668 boot the ADR-300 second-request rule still admits one REST request at a time (rest_max_inflight 1, seen on the bench). Not shown: browser behaviour with a WebSocket client open on a 7668 boot. The cause of the 7668 state is not fixed here: the boot samples show setup() ends with 23540 B on good and bad boots alike, so the split happens after setup().
<!-- SECTION:FINAL_SUMMARY:END -->
