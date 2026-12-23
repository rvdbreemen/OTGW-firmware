---
id: TASK-3329
title: >-
  Telnet key M: read-only internal heap block map to find what pins the largest
  free block on .63
status: Done
assignee:
  - '@claude'
created_date: '2026-12-09T05:06:44Z'
updated_date: '2026-12-23T08:03:54Z'
labels:
  - sat
  - heap
  - diagnostics
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1293000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench unit .63 (zaphod-classic-s3, boot 44, 2026-12-07 22:51, image fa4b7ba6, remote telemetry on) shows maxblock constant at 7664-7668 since about 13 minutes after boot (98.8 percent of 112450 s under 8192, histogram 485/294/110943/601/1), so /api/v2/device/info answers 503 low heap (the handler floor of TASK-3276, restAPI.ino sendApiBusyLowHeap) for more than 30 hours while /health stays 200. Free heap is 26 KB, so the largest block is held by a fixed allocation, not by the telemetry TLS churn (which returns to 26352 B after each connect). Read-only data cannot name the holder. Add a read-only telnet key M that prints the internal-heap block map: heap_caps_get_info (total free, largest free block, number of free blocks, minimum free) for MALLOC_CAP_INTERNAL and a sorted list of the free blocks with their sizes and addresses, so the layout around the holder is visible. Source: coordinator order 2026-12-09 06:05 after the .63 inspection (raw data OTGW-field-data/bench-63/2026-12-09-503-maxblock/). Do not build or push before the build and bench slots of webui 3320 and ux 3323 (one build at a time, one bench owner per unit).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test of the block-map formatter is red before the header exists and green after
- [x] #2 Bench: key M on .63 in a boot with a largest free block under 8192 B shows the free-block list; the output is stored in OTGW-field-data/bench-63
- [x] #3 Bench: key M on .76 for comparison; key M changes no settings, and the largest free block is back at its earlier level within 10 seconds after the dump
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
TASK-3329 port plan (2026-12-21, otgw-dev). 1) New commit on top of 84239ef68 (after the beta chain lands): take heapMapDiag.h and tests/test_heap_map_diag.py from 71106188f unchanged, re-apply the key M hook in handleDebug.ino, the print in helperStuff.ino and the include in OTGW-firmware.h by hand (the patch only fails on the banner lines), all under _VERSION_PRERELEASE like the other diagnostics; own prerelease bump. 2) Static RAM: HeapMap is about 0.9 KB of BSS in the prerelease image; scripts/check_static_ram.py will go red against the 705 baseline. Options: allocate the HeapMap from PSRAM when present and from the internal heap only while M runs (then freed: adds a transient), or accept +0.9 KB and raise the baseline in the same commit with the reason. Recommendation: allocate on key press (heap_caps_malloc before the walk, never inside the walker lock, free after printing) so a release image and an idle prerelease pay nothing; the map then reports its own allocation in the self effect. 3) Evidence: test_heap_map_diag red/green kept, plus a source check that the hook is prerelease-only and that the walker callback does not allocate; check_static_ram.py green; area tests by the grep rule (handleDebug, helperStuff); evaluate --quick. 4) Bench (bench-tester): key M three times on a LOW and on a GOOD boot of .63 and once on .76; outcomes A to E decided before the read. Not in 705.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-09 07:3x otgw-dev, analysis for the coordinator (no code): is maxblock 7668 a fixed, repeatable largest block? FACTS: .63 (image fa4b7ba6, PSRAM): maxblock 7664-7668 for 98.8 percent of 112450 s (maxblock_hist 485/294/110943/601/1), /device/info 503 low heap (restAPI.ino sendApiBusyLowHeap, floor 8192). .76 (beta.580+8f66a88, no PSRAM, bench-tester 07:26): 7 of 8 refusals show maxblock 7668, one 12788, free heap 20228-23456; those refusals come from the ADR-300 admission rule (heap >= 22528 AND maxblock >= 8192), not from the low-heap floor. Telemetry-off arm on .63 (06:08-06:17): no recovery. INFERENCE (not proven): the same number on two units with different images and different PSRAM state points at geometry, for example the largest gap between two long-lived allocations or the tail of an internal heap region after boot, not at a leak that grows. A fixed block does not explain why .76 sometimes shows 12788: that needs the layout at those moments. WHAT M SHOULD MEASURE (to decide between: region geometry, one long-lived allocation pinning the gap, a transient that does not coalesce): (1) heap_caps_get_info for MALLOC_CAP_INTERNAL: total free, largest free block, minimum free, free block count, allocated block count; (2) the free blocks sorted by size, top 16, each with address and size, so the 7668 block has an address; (3) the same address list on a fresh boot of the same image, 2 minutes after boot and when stuck: if the 7668 block sits at the same address every time it is geometry, if it moves it is fragmentation; (4) the allocated block directly before and after the 7668 block (address, size), because the neighbour names the pin; (5) per-region numbers if the pinned IDF offers a heap walk (heap_caps_walk or heap_caps_print_heap_info): NOT verified in the pinned framework headers, to check before coding. Output only through Debugf lines, bounded line count, no allocation in the formatter. RULE-OUT LIST for the number: the telnet dump itself allocates (take one sample, repeat 3 times and compare), and the polls of the bench-tester change free heap by 2-3 KB at the instant of reading (maxblock in the tcpring stayed 7664 over 240 s, so the block itself is stable).

2026-12-09 07:4x otgw-dev, IDF API check for M (coordinator requirement 1). Checked in the pinned framework: D:\DevData\platformio\packages\framework-arduinoespressif32-libs (package.json 5.5.0+sha.9bb7aa84fe), file esp32s3/include/heap/include/esp_heap_caps.h. PRESENT: heap_caps_get_info (:283), heap_caps_get_largest_free_block (:246), heap_caps_print_heap_info (:296), heap_caps_walk and heap_caps_walk_all (:504, :512) with callback bool(walker_heap_into_t{start,end}, walker_block_info_t{ptr,size,used}, user_data) (:468-495). So per-region geometry (start/end of every internal heap region) and every block with address, size and used flag are available, and the neighbour of the largest free block can be named by address. sdkconfig: CONFIG_HEAP_POISONING_LIGHT, tracing off, so no owner per block (heap tracing and task tracking are not compiled in): M can name the neighbour by address and size, not by allocating task. Design consequence: the walker holds the heap lock and must not allocate, so the callback only fills a static array (bounded, e.g. 256 entries of address, size, used, region index; the count of dropped blocks is reported), and Debugf prints after the walk returns; print_heap_info is not used because it prints from inside the lock. Self-effect of M (coordinator requirement 2): measure heap_caps_get_largest_free_block and free heap just before the walk and just after the last print, three times in a row, and write the delta in the result; the static array is BSS, so it removes about 256*12 B from the internal heap permanently: say so in the result, or reuse an existing scratch buffer. Not verified: that the static array size fits the .76 and .63 internal heap budget; check the build map before choosing the size.

Build 2026-12-09 08:07:37-08:17:06: build.bat esp32-combo, HEAD 07025e96724d34a501c0c402f43dd6db1cf80c3e, 2.0.0-beta.581+07025e9, 'Build completed successfully!', 4 images. Basis origin/dev 56548a581. Bench-only image (do not publish). MEASURED size from the ELF (xtensa-esp32s3-elf-nm -S): g_heapMap 708 B BSS, s_heapMapReq 1 B, heapMapTick 523 B + heapMapWalker 443 B flash (the earlier 0.9 KB was an estimate; g_tcpRing for comparison 2884 B). app .ino.bin 2291328 B md5 3ff34218c1c066583f290d026cbb84bf; littlefs.bin 655360 B md5 cf8630595ae09d7449bec6917a405652; artifacts in wt-3329/build/.

Reading the map (decided before the first bench read, so the result cannot pick its own meaning). Facts behind it: .63 sat 98.8 % of 112450 s with the largest block 7664-7668 B under the 8192 B handler floor (restAPI.ino:296-312); .76 refusals show 7668 in 7 of 8 lines. The map prints per region the free blocks with address, size and the used block before and after each; no owner (no heap tracing), so a neighbour is an address and a size.
Outcome A, same free block (same address, 7664-7668 B) on a fresh boot and in the stuck state, same neighbours: geometry. Something allocated early in boot splits the region at a fixed place. Next step: name the two neighbours by address and size (match the sizes against boot-time allocations: task stacks, TLS or lwIP pools, mbedtls buffers; compare with the .elf map), then move that allocation or give it a fixed home. Check the same address on .76.
Outcome B, the largest free block is large on a fresh boot (above 8192 B) and a 7668 B block only appears later: fragmentation or a later pinning allocation. Next step: repeat key M at +2, +10, +30 min and after the first TLS connect and the WiFi drop, find the interval where the block shrinks, and list who allocates in that interval (telemetry upload, first TLS connect, the WiFi reconnect around 1405 s after boot, MQTT, WebSocket). The used block after the free block is the first suspect to name.
Outcome C, the largest block is another number (not 7664-7668) or sits in another region: the 7668 hypothesis is gone. Next step: record the new number and region, drop the geometry reading, and re-read /api/v2/device/info against the region that holds it (the 503 uses the largest block of the internal heap, so a bigger block in a region the allocator does not use for that request would be a different question).
Outcome D, several free blocks near 7.6 KB (not one): normal fragmentation spread, no single pinner. Next step: the sum is the limit, not one neighbour; look at the allocation size mix rather than at one address.
Self effect: every dump prints its own free heap and largest block before and after; if the largest block changes across the dump, treat the first read as the evidence and the second as the cost of printing. Three dumps in a row per unit and state; one poll at a time; no REST polling during the read.
Not claimed: the map names no owner; it does not show who allocated the neighbour, only where it is.

2026-12-21 19:5x otgw-dev, picked up on the coordinator's order after TASK-3651. The code exists: commit 71106188f on lane/task-3329-heapmap (2026-12-15, never benched, never on dev): heapMapDiag.h (143 lines, pure collector fed by heap_caps_walk, no allocation inside the lock, regions with start/end, the 16 largest free blocks with used neighbours, self effect before/after), handleDebug.ino key M (4 lines), helperStuff.ino print (30 lines), OTGW-firmware.h include, tests/test_heap_map_diag.py (red 4 failures 2 errors before the header, green 10/10 after; a dropped next-neighbour mutant fails 3). The lane branch also carries unrelated local merges, so it is NOT merged: only those five files are ported. git apply of the 3 edited files fails only on the version banner lines (line 1); the header and the test are new files.

New fact for reading the map (2026-12-21): maxblock 7668 is a constant across builds and boards (.63 704 and 705, .76 beta.521, ADR-165 table, 557, 698), and 705 has 1572 B less static RAM than 704 yet hit 7668 on 1 of 4 boots: it does not move with the statics. INFERENCE: it is the whole RTC FAST heap region (CONFIG_ESP_SYSTEM_ALLOW_RTC_FAST_MEM_AS_HEAP 1; RTC FAST 8 KB at 0x600FE000, .rtc_reserved 40 B). Outcome E is added to the pre-registered reading: the 7668 block sits in the region whose start is 0x600FE000 and is that region's only free block = the RTC region is untouched and every DRAM free block is smaller; then the question is which used blocks split the DRAM free space on a low boot versus a good boot (9716 and 12788 on 705).

2026-12-22 otgw-dev-2: the telnet answer of key M and the comment in heapMapDiag.h now say that the heap walk runs inside a critical section per region, so it can cost an OpenTherm frame: not during a timing measurement. The host test accepts addresses longer than 8 hex digits (64-bit host). Comment and text only.

2026-12-23 otgw-docs, RC1 close-out on the coordinator's order. AC2 and AC3 now carry the texts Robert approved; the old texts are quoted in the waiver lines below.

Waiver AC2 (Robert, DM 1584848942112313375): "A" for "key M run on .63 in the 503 state before any reset (option A, new text: key M op .63 in een opstart met een grootste vrij blok onder 8192 byte toont de lijst met vrije blokken; de uitvoer staat in OTGW-field-data/bench-63)"

Waiver AC3 (Robert, interactive 09:43): "A. Ja, aanpassen (Recommended)" for "key M changes no state (heap unchanged); new text: key M changes no settings, and the largest free block is back at its earlier level within 10 seconds after the dump"

AC1: red without the header and green after (notes above); tests/test_heap_map_diag.py rerun today on 81f2e2cf7, 14 tests OK. AC2 and AC3 left open for the bench-tester. Limit for AC3: boot B2 shows 22516 again after 10 s; for boot A the ledger says the return was not measured closer than 14 s.

2026-12-23 bench-tester: AC2 and AC3 ticked on the new texts, no new run. AC2: bench-63/2026-12-22-heapmap/boot07.txt and bench-63/b2/heapmap/boot02.txt, walk largest free block 7764 B (the RTC region; DRAM blocks 7028 and 7476 B), free-block list shown. AC3: bench-76/b2/ac10 keym_bootA.txt and keym_bootB2.txt, settings diff empty; boot A live maxblk=25588 about 1.0 s after the dip to 17396; boot B2 22516 again about 9.9 s after the dump (from the telnet prefix, which refreshes periodically; narrow margin).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: host test of the block-map formatter, red without the header and green after; 14 tests OK on 81f2e2cf7.
AC2 (new text): LOW boot dumps bench-63/2026-12-22-heapmap/boot07.txt and b2/heapmap/boot02.txt show the free-block list, largest free block 7764 B (ticked by the bench-tester).
Waiver AC2 (Robert, DM 1584848942112313375): "A" for "key M run on .63 in the 503 state before any reset (option A, new text: key M op .63 in een opstart met een grootste vrij blok onder 8192 byte toont de lijst met vrije blokken; de uitvoer staat in OTGW-field-data/bench-63)"
AC3 (new text): .76, settings diff empty; largest block back about 1.0 s after the dump in boot A and about 9.9 s in boot B2 (ticked by the bench-tester).
Waiver AC3 (Robert, interactive 09:43): "A. Ja, aanpassen (Recommended)" for "key M changes no state (heap unchanged); new text: key M changes no settings, and the largest free block is back at its earlier level within 10 seconds after the dump"
Risk that stays: the 503 state itself was not reproduced for the dump; boot B2 is within the 10 s by a narrow margin, read from the periodically refreshed telnet prefix. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
