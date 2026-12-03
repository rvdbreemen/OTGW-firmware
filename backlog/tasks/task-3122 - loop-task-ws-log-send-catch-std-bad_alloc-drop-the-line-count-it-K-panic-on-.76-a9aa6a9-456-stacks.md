---
id: TASK-3122
title: >-
  loop-task /ws log send: catch std::bad_alloc, drop the line, count it (K panic
  on .76, a9aa6a9/456 stacks)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-27T12:33:00Z'
updated_date: '2026-12-03T17:31:00Z'
labels:
  - webui
  - heap
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1177000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The 456 K panic on the unit without PSRAM was an uncaught std::bad_alloc from operator new in deque<AsyncWebSocketMessage>::emplace_back (ESPAsyncWebServer 3.11.2 _queueMessage), reached through textAll() from sendLogToWebSocket (webSocketStuff.ino:469) on the loop task. canSendWebSocket() only sees the total free heap, which was over 3072. The heap was fragmented (dip snapshot 13:19:09: free 3892, max_block 484). Evidence: OTGW-field-data/bench-61/2026-11-27_b1k/, OTGW-field-data/bench-61/2026-11-27_456/crash_run1/decoded.txt, decode note OTGW-field-data/_comms/decode_456_76_k_panic_2026-11-27.md. Draft by otgw-architect: OTGW-field-data/_comms/task_draft_ws_cooldown_and_badalloc_2026-11-27.md. Bench basis: the unit without PSRAM (.76), K runs with emulated browser tabs. Owner: otgw-dev. Not verified: other loop-task allocations that can throw (see AC3).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every textAll()/text() call on the loop task in webSocketStuff.ino sits inside try { ... } catch (const std::bad_alloc&) { ... }, keepalive and log broadcast included (grep the call sites). The catch counts a drop (iWsDropsTotal) and a new counter ws_alloc_fail in GET /api/v2/device/info, and logs at most once per 10 s
- [x] #2 Host test with a stub textAll() that throws std::bad_alloc, calling the real sendLogToWebSocket: no terminate, the counter rises, wsSafeBufBusy is false afterwards; red on the code before the change, and a mutant without the catch fails it
- [x] #3 A grep note in the task lists other loop-task allocations that can throw (std containers, make_shared, String growth) in MQTTstuff, restAPI and OTGW-Core, with a judgement for each; only the /ws sites are fixed here, the others become their own tasks if needed
- [x] #4 Bench on the unit without PSRAM (otgw-bench-tester): K x3 with this build, no panic; ws_alloc_fail > 0 in at least one run, otherwise the run is reported as 'path not hit'
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-27 16:08 otgw-dev: pushed to origin/dev as merge commit f13bca537dcfa588c2e9d020bc44786e45cf384c (ff-only on c1326b990); the fix commit 3f9176298 (githash 3f91762, image 2.0.0-beta.458+3f91762) is its second parent and src/ is identical to it. Fix: every /ws broadcast goes through wsTextAllNoThrow(), which catches std::bad_alloc, drops the message, counts it (hd_ws_alloc_fail in /api/v2/health) and logs once per 10 s. Evidence: tests/test_ws_send_nothrow.py (4 tests, real send paths against a throwing textAll stub, mutants red); bench .76 with K x3 on 3f91762 = 0 panics in 3 (a9aa6a9: 2 of 3), the catch fired 502x in run 2; soaks 61 min on .63 and 71 min on .76 passed (bench-tester verdict files via coordinator). The commit message of 3f9176298 names TASK-3119 only (TASK-3122 files were not on its base). Still exposed, same family (the /ws broadcast path): client->close() in webSocketEvent reject branches, cleanupClients(), closeAll() (control-frame allocation); other loop-task allocations (MQTT publish gated only below 3072 B, String/vector growth, telnet) not audited.

otgw-architect verification 2026-11-27 21:xx (D-class triage): AC1 holds: every /ws send on the loop task goes through wsTextAllNoThrow() (webSocketStuff.ino:383, 425, 493, 498; only textAll at :467 inside try/catch), drops count via wsNoteSendStatus -> iWsDropsTotal (:454), hd_ws_alloc_fail in sendDeviceInfoV2 (restAPI.ino:3544), log once per 10 s (WS_ALLOC_LOG_INTERVAL_MS). AC2 holds: tests/test_ws_send_nothrow.py + test_platform_tcp_abort_where.py 16 passed 1 skipped (rerun 21:xx); mutant red per commit 3f9176298 message. OPEN: AC3 (the grep note with a judgement per site in MQTTstuff/restAPI/OTGW-Core is not written; the 16:08 note says 'not audited'). AC4 is a bench AC for otgw-bench-tester: evidence OTGW-field-data/_train/b1rel61b.verdict.txt:3 'K x3 on this build BEFORE the soak ... 0 panics in 3 runs' and b1rel2.verdict.txt:13 'hd_ws_alloc_fail +502 in run 2'.

2026-11-27 otgw-bench-tester, AC4 evidence (read by me in this session): .76 (OTGW32, no PSRAM) on beta.458+3f91762 (HEAD 3f9176298ff2, assert-head exit 0, ino sha256 a63ff46c...ca41): K x3 BEFORE the soak, 0 panics in 3 runs, hd_ws_alloc_fail +502 in run 2 (so the catch path was hit, not just 'path not hit'). Source: OTGW-field-data/_train/b1rel61b.verdict.txt line 3 and b1rel2.verdict.txt line 13; run data bench-61/2026-11-27_458 and NAS runs/ABC3F_76.

Also on that build: 60+ min soak b1rel61b on .76 PASS (71 min, bootcount constant, 0 panic, hd_enter_critical 0, hd_ws_alloc_fail 0 since a clean reboot) and the B2 build 7d20639 soaks (b2rel PASS .63, b2rel61b2 PASS .76, b2rel61 FAIL = my own two overlapping browsers). NOT covered by AC4: the post-K stall/CRITICAL loop after release is still there (not a panic).

AC3 inventory, 2026-12-03 18:3x, tree origin/dev 38900b7c7 (all FACT unless marked). Exceptions are ON: platformio.ini has no -fno-exceptions (grep 0 hits) and the one catch in src/ (webSocketStuff.ino:526, wsTextAllNoThrow) was hit 502x on .76 (hd_ws_alloc_fail), so a std::bad_alloc is a throw, and where no catch sits above it, an abort. Only try/catch in src/: webSocketStuff.ino:526-528 (git grep -n -E 'catch *\(|try *\{' src/OTGW-firmware, minus struct names). Inventory command: git grep -n -E 'make_shared|make_unique|std::(vector|deque|map|function)\b|[^_a-zA-Z]new +[A-Z][A-Za-z_]+[(\[;]' -- 'src/OTGW-firmware/*.ino' 'src/OTGW-firmware/*.h' 'src/OTGW-firmware/*.cpp', comment lines removed: 8 hits in total.

Per file: MQTTstuff.ino 0 throwing-allocation sites, OTGW-Core.ino 0 (both: grep for make_shared, make_unique, std containers, std::function, new, push_back, reserve, resize returns only comments; their heap use is fixed buffers and Arduino String, 2 and 9 'String ' words). restAPI.ino 3 sites, all std::make_shared: :2224 DebugDumpSnap (guarded: platformMaxFreeBlock() < 8192 at :2220), :3253 DeviceInfoSnap (guarded: DEVICE_INFO_MIN_HEAP_BLOCK at :3243), :3917 Dl in sendRemoteTelemetryDownload (NOT guarded before the allocation; Dl is about 230 B; the 8192 guard at :3961 belongs to the next function). Outside the three files: SATcontrol.ino:4798 and graphHistoryStuff.ino:114 (both guarded 8192), jsonChunked.h:117 make_shared<RestEmitFn> in restSendChunked (not guarded in the helper; 3 callers, all in restAPI.ino), webServerCompat.h:662 new (std::nothrow) (safe by construction), networkStuff.ino:350 std::vector of 2 pointers in the WiFiManager menu (boot, tiny), SATble.ino:474-538 std::string in the NimBLE callback (library task, not loop or async_tcp).

Which task: restAPI handlers do NOT run on the loop task. They run on async_tcp (restAPI.ino:44-45, :107, :842), so a bad_alloc there has no catch above it and aborts (field case: TASK-2910, .61 beta.388, 2026-11-19, processAPI -> sendApiBusy -> addHeader, restAPI.ino:220-223). TASK-2910 fixed only the 503 path (sendApiBusy aborts the connection below REST_BUSY_MIN_MAXBLOCK 4096, restAPI.ino:226). The admission in processAPI (restAPI.ino:2832-2845) checks connection cap and in-flight cap but not the heap, so an admitted request at a floor heap reaches restSendChunked / make_shared / beginChunkedResponse / addHeader with no guard. INFER: at that heap level the library has probably already failed earlier (new AsyncWebServerRequest), so the marginal gain of one more guard is real only for the window between 4096 B and the size of the largest handler allocation; not measured. String growth: Arduino String on ESP32 grows with realloc and reports failure through the invalid flag, no throw (UNVERIFIED here: the Arduino core copy was not found on this machine; from the core source as I know it). Library-internal allocations (espMqttClient, ESPAsyncWebServer deque/queue) are out of scope here (library rule); the /ws one is the fixed TASK-3122 AC1 site.

Verdict per site: MQTTstuff 0 sites: nothing to fix (FACT). OTGW-Core 0 sites: nothing to fix (FACT). restAPI :2224 and :3253, SATcontrol :4798, graphHistoryStuff :114: guarded, no change (FACT: guard lines cited). restAPI :3917 Dl and jsonChunked.h:117: unguarded on async_tcp; ONE follow-up task for both (admission gate on the heap in processAPI, plus the Dl flag order: downloading.exchange(true) at :3908 is set before the allocation, so a throw leaves the slot taken, moot after an abort but not after a nothrow variant). networkStuff.ino:350, SATble, webServerCompat.h:662: no action. Candidates for new tasks: 1 (cap is 5).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: every /ws broadcast goes through wsTextAllNoThrow(), webSocketStuff.ino:383,425,493,498 and the catch at :526 (architect check 2026-11-27, re-read in the inventory of 2026-12-03). AC2: host test with a throwing textAll stub, red on the code before 3f91762, green after, and a mutant without the catch fails it (see notes 2026-11-27 16:08). AC3: grep inventory with the exact command and per-site verdicts in the notes of 2026-12-03: MQTTstuff 0 and OTGW-Core 0 throwing-allocation sites, restAPI 3 make_shared sites of which 2 guarded and 1 not, plus 5 sites in other files; REST runs on async_tcp not the loop task; one follow-up task for the two unguarded async_tcp sites. AC4: .76 K x3 on beta.458+3f91762, 0 panics, hd_ws_alloc_fail +502 in run 2 (otgw-bench-tester, 2026-11-27). NOT verified: the String-does-not-throw statement (Arduino core copy not found on this machine) and the claim that a guard between 4096 B and the largest handler allocation matters in the field (INFER, not measured); library-internal allocations are out of scope.
<!-- SECTION:FINAL_SUMMARY:END -->
