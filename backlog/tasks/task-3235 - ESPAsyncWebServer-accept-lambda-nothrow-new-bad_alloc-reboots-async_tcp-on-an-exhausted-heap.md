---
id: TASK-3235
title: >-
  ESPAsyncWebServer accept lambda: nothrow new, bad_alloc reboots async_tcp on
  an exhausted heap
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-03T21:56:00Z'
updated_date: '2026-12-27T04:27:26Z'
field_updated_at:
  status: '2026-12-27T04:27:26.012Z'
  assignee: '2026-12-24T18:37:34.961Z'
  content: '2026-12-27T04:27:26.012Z'
labels:
  - firmware
  - heap
milestone: 2.0.0
dependencies: []
priority: high
workflow_history:
  - at: '2026-12-24T18:37:34Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T13:29:26Z'
    checked: {ac: [1, 2, 5, 6]}
  - at: '2026-12-26T23:14:29Z'
    checked: {ac: [3]}
  - at: '2026-12-26T23:24:06Z'
    checked: {ac: [4]}
  - at: '2026-12-27T04:27:26Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench 2026-12-03 22:39 (.76 no PSRAM, beta.527+6dbfc28, TASK-3230 sweep arm 2@8, evidence OTGW-field-data/bench-76/2026-12-03_task3230_beta527/sweep/crashlog.json): PANIC, reboot cause Exception/panic, core dump task async_tcp. Decoded here with xtensa-esp32s3-elf-addr2line against the 527 .elf: panic_abort <- abort <- std::terminate <- __cxa_throw <- operator new(unsigned) <- AsyncWebServer ctor accept lambda (ESPAsyncWebServer 3.11.2 src/WebServer.cpp:44-56, std::function invoker) <- AsyncServer::_accepted (AsyncTCP.cpp:1588-1590) <- handle_async_event (AsyncTCP.cpp:312). Cause (FACT, read in the source): the lambda does a plain new AsyncWebServerRequest(...) at WebServer.cpp:50; plain new throws std::bad_alloc when the heap is exhausted, nothing catches it, so std::terminate aborts the unit. The if (r == NULL) branch right after it (abort the client, delete it) is dead code. AsyncTCP itself uses new (std::nothrow) at every allocation (AsyncTCP.cpp:417-519, 1564, 1571) and tcp_aborts the pcb. The AsyncWebServerRequest constructor allocates nothing (empty strings, captureless callbacks), so nothrow new covers the whole object creation. Heap before the reboot: free 4060 B, maxblock 980 B, 12 active pcbs, 10 tx pcbs. This is the end of the TASK-3024 chain (heap exhaustion under load) but a separate defect: any accept on an exhausted heap reboots the unit, with or without the ADR-300 gate (the gate runs in the REST handler, after accept). Whether beta.525 under the old rule panics the same way is being run by the bench-tester (A/B); the defect exists on any build with this library.

new (std::nothrow) alone is not enough. In our image it calls the normal new and catches the error, and that error needs 100 B; without them the firmware still restarts. ADR-393 (Accepted, 0bd0e158d) adds two functions of our own.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red host test on the real accept lambda text from the library WebServer.cpp: with an allocator that fails, the unpatched lambda throws bad_alloc (uncaught = would terminate); the patched lambda returns, aborts and deletes the client
- [x] #2 Build-time patch of WebServer.cpp:50 as in ADR-393, sha256-keyed, in a module next to scripts/espasyncws_parse_patch.py; it does not wait for TASK-3231. An unknown upstream file stops the build.
- [x] #3 esp32-combo build shows the patch applied; bench-tester repeats the TASK-3230 sweep arm 2@8 on .76: no Exception/panic from async_tcp bad_alloc (connections may be refused). After the load stops, within 5 minutes the page loads, ws_clients and the counters of running REST requests and page files are back at their values from before, and free memory is back at about its level. A unit that stays up but does not answer is a fail.
- [x] #4 Decision recorded on the accept-time heap floor (refuse before allocating when maxblock is under a floor): needs bench numbers, separate task if wanted
- [x] #5 Our own operator new and operator new[] with std::nothrow_t are in the image. The build stops when the linker map shows them from libstdc++.a or has no cross reference table; red on a map of today's build.
- [x] #6 On a test unit, with a build that is never released: all free memory is taken for a moment, new (std::nothrow) returns null and the unit keeps running; the same test restarts the old code.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN (no code, no build, go/no-go is the coordinator's). FACTS: crash = uncaught std::bad_alloc from 'new AsyncWebServerRequest' in the accept lambda, ESPAsyncWebServer 3.11.2 src/WebServer.cpp:44-56 (new at :50, NULL check at :51-54 is dead under C++ exceptions), called from AsyncServer::_accepted (AsyncTCP.cpp ~1588) on the async_tcp task. AsyncTCP's own accept path already uses new (std::nothrow) with tcp_abort on NULL (AsyncTCP.cpp:1563 event, :1571 AsyncClient), so (a) copies the library's own idiom. The ctor of AsyncWebServerRequest (WebRequest.cpp:40-) allocates nothing else itself (members are default-constructed empty Strings/lists, callbacks are plain function pointers). Other throwing allocations exist later on the same task (make_shared of _this, response objects, std::list nodes): (a) closes the accept path only. OPTIONS. (a) build patch of WebServer.cpp: 'new AsyncWebServerRequest(...)' -> 'new (std::nothrow) AsyncWebServerRequest(...)', so the existing if (r == NULL) { c->abort(); delete c; } becomes live. Lines touched: 1 (WebServer.cpp:50) plus <new> include if missing. Heap cost: 0 B RAM, a few bytes flash. Mechanism: second file in scripts/espasyncws_patch.py (sha256-keyed BASE/PATCHED for WebServer.cpp like the ADR-301 header, PatchError on any other upstream file, hook in patch_pio_libs.py). DEPENDS on TASK-3231 landing (module and hook are in ba31cec8e in lane adr301-t2, not on origin/dev). Effect: a refused accept = the client sees a closed connection and retries; no reboot. (b) pre-accept memory check: refuse in AsyncTCP tcp_accept (AsyncTCP.cpp ~1546, lwIP thread) when the largest free block is under a floor, before the event and the AsyncClient are allocated. Needs a second patch (AsyncTCP.cpp, ADR-232 module), a floor value (sizeof(AsyncWebServerRequest) is UNKNOWN to me, not measured; floor needs bench numbers = AC4), and it runs in the tcpip thread. Heap cost 0; risk: floor too high refuses healthy connects. (c) both. (d) rejected for now: try/catch of std::bad_alloc around every callback in AsyncTCP handle_async_event: covers all throws but leaves a half-run handler (request state, REST slot) undefined. RECOMMEND (a) now, (b) only after a bench measurement of maxblock at refusal (AC4, separate task). TEST red/green on the host: cut the real lambda text out of the libdeps WebServer.cpp (as test_rest_gate_diag cuts restAPI.ino), compile with a global operator new that throws bad_alloc or returns NULL when armed, stub AsyncClient (abort/delete counters) and AsyncWebServerRequest ctor. Unpatched text: armed new throws (RED, would terminate); patched text: returns, abort called once, client deleted once, no leak (GREEN). Also the patch-module test like tests/test_espasyncws_mutex_patch.py (applies to the pinned file, refuses a changed file, idempotent). CANNOT PROVE: real heap behaviour at the dip, that bad_alloc at this line is the only throw that kills async_tcp, that the web UI copes with refused connects (UI keeps rest_max_inflight requests in flight and retries: bench), the value of any floor, and the two idle hangs (no panic, different failure). BENCH: bench-tester repeats the TASK-3230 sweep arm 2@8 on .76 (AC3) after build. ADR: a library patch of this class had ADR-301, so a Proposed ADR via adr-kit when go is given (number to be reserved by the coordinator).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
ROBERT 2026-12-04 07:34 (interactive, quoted by the coordinator): 'Ja, inplannen' on the nothrow patch (ADR-322). Reading: planned for the next candidate after host test, build and bench; NOT an acceptance of ADR-322 and NOT an approval to push. The library-patch approval stays open until his own word.

ADR-322 revised 07:4x after the architect gates (Completeness, Consistency): Status quotes Robert's words with the reading above; the four Status History entries that adr relate signed as the user are re-signed Agent: Claude (otgw-dev) (Proposed, unpushed); open question 2 (bench 2@8) is deferred to the bench AC, question 3 (pre-accept floor) to a separate decision after the AC4 measurement; Must Not now says the patch does not change the stall arms of the TASK-3230 sweep.

ADR number clash found 2026-12-10 23:0x (otgw-docs): the notes of this task and the lane commit c59979b6b call the nothrow-patch ADR 'ADR-322', but docs/adr/ADR-322 on origin/dev is the SAT underfloor cold cutoff (amends ADR-311), and the highest ADR number on origin/dev is ADR-337. The lane's ADR file and its README entry will collide at landing. Nothing was renumbered by otgw-docs; the number to cite is otgw-architect's call (told in one line).

Answer of otgw-architect, 2026-12-10 23:06 (cross-session message, Agent: Claude otgw-architect): the nothrow ADR cannot keep ADR-322. It is renumbered at landing to the next free number on origin/dev at that moment, with adr-kit 'adr-renumber ADR-322 --to ADR-NNN --apply', run in the lane that owns it (lane/task-3235-nothrow); no hand edit of the ADR file or the README. Facts checked by the architect: origin/dev 2f75e3807 holds ADR-322 (underfloor cold cutoff), the highest ADR there is ADR-337, ADR-338 is taken by the architect's own unpushed lane lane-architect-start1b, so today the next free number would be ADR-339. Until it lands the patch plan cites it by title: 'the TASK-3235 nothrow ADR (number assigned at landing)'. A fixed number now could collide again.

Milestone set by Robert, interactive CLI, before 15:01 (table 'Milestones' answered 'Ja, zo toepassen')

2026-12-24, otgw-architect: criteria follow ADR-393 (Accepted, 0bd0e158d). Robert, typed in the coordinator session, read 02:37 on 2026-12-24: "Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee." The coordinator read the full text; Robert did not.

the ADR draft with number 348 on lane/task-3235-nothrow is replaced by ADR-393. The host test and the patch file on that lane can be used again; the number in the patch comment must change, so its sha256 changes too.

planned by the coordinator after the RC2 work and before RC3.

2026-12-24: change A of OTGW-field-data/_comms/dropped-events_2026-12-24.md is part of this task (the gateway can always clean up a broken web connection, also when it missed the message about it). This task does not land without it. Robert, interactive in the coordinator session, answer received 08:52 on 2026-12-24: "Ja, meenemen (Recommended)".

Old text of AC2: Build-time patch of WebServer.cpp (new (std::nothrow) AsyncWebServerRequest) applied by scripts/espasyncws_patch.py like the ADR-301 mutex patch: sha256-keyed, refuses an unknown upstream file, test in tests/

Old text of AC3: esp32-combo build shows the patch applied; bench-tester repeats the TASK-3230 sweep arm 2@8 on .76: no Exception/panic from async_tcp bad_alloc (connections may be refused)

2026-12-24 17:06 (otgw-heap): code and tests are in commit b1fa9b6a7 on lane/task-3235-accept, base 368932498, version beta.861, local only. NOT compiled and NOT tested: no build or test may run before the RC3 test run is done. Only a text check of the linker map of trial build 840 ran: check_nothrow_new.py rc 1, both operators come from libstdc++.a, as AC5 expects for the old code. No AC is ticked.

What the change does: the web server patch of ADR-393 (one line), our own operator new and operator new[] with std::nothrow_t (nothrowNew.cpp), a check of the linker map in build.py, change A (AsyncTCP reserves the event for a broken connection when it accepts it) and the field webfiles in debug/restgate for AC3.

Two more faults, found by reading: (1) the refusal does abort() and then delete, and a waiting error event still points at the deleted client. Today that code never runs; ADR-393 alone would make it run. (2) A connection that is reset before the accept event is handled leaves its client object (196 B) behind until a restart. Both are repaired in the same AsyncTCP patch. Upstream knows both: ESP32Async/AsyncTCP#118 (repaired in 3.5.0) and #128 (repaired in 3.6.0). Change A is not repaired in its main branch 3f34da9c5.

Lands only with ADR-397 accepted (amends ADR-232 and ADR-393) and green tests. Bench request with limits: OTGW-field-data/_comms/bench-request-3235.md. The test code of AC6 is a separate patch there and is never released.

2026-12-24 17:14 (otgw-heap): commit 7e1d0c984 corrects a comment in the AsyncTCP patch and its checksum. In our build _tcp_close() runs in the calling task under the lwIP core lock, which is not recursive. Rule of ADR-397: never delete an AsyncClient in code that holds that lock, or the gateway hangs.

Search for that rule, asked by otgw-architect: all libraries of the esp32-combo build, src and the Arduino core were searched for the lock and for AsyncClient. No place breaks the rule. Limit: it was a text search, so a call through a function pointer would not show.

Calculated, not measured: 40 B per open connection for the reserved event and 196 B per lost client object, both plus what the allocator adds. otgw-architect wants the result of the host test (which of the three versions is red, and on what) and the loss per connection that otgw-bench-63 measures on beta.855.

Bench 2026-12-24, otgw-bench-63, unit .63, 2.0.0-beta.855+3ede088 (code without the change of this task): leak shown. 80 connections broken off with a RST while the web server task was at work on two ordinary requests cost 14440 B of free memory (180.5 B per connection, 3208/3604/4024/3604 B per 20). 80 of the same attempts with an ordinary close cost 0 B. Nothing came back in the next 130 s; after a restart the memory was free again. The same connections on a quiet unit (17:08) cost 0 B, so a flat result only counts with at least 15 attempts in which the task was busy. Which object stays behind was not measured. Comparison run for the new build: leak_sync.py, same folder.

On dev in the merge 291a85ceb (2026-12-24), change of beta.861. The alpha zip is in #alpha-testing, message 1585755486538432614.

2026-12-25 otgw-docs, evidence opened and read back. The change is on dev (1cff0b0df, beta.861) and ADR-397 is Accepted. The host tests ran 21 of 21 and 7 of 7 in the full test run on 240132f1c, the code of 2.0.0-beta.883 (OTGW-field-data/_evidence/cand-883/result.txt).
#1: tests/test_espasyncws_accept_patch.py on the real function: the old code lets the error out (threw=1), the patched code refuses the connection once and removes the client.
#2: scripts/espasyncws_accept_patch.py; test_another_file_stops_the_build_and_is_left_alone.
#5: the build of beta.861 says check_nothrow_new OK. The map of a build before the change is red (trial build 840, both operators from libstdc++.a), and so is a map without the table (test_no_table_or_no_name_is_red).
#6: on an OTGW32 with test images that are never released: the old code restarted 3 of 3 times, the new code returned null 3 of 3 times without a restart (build ledger lines of 2026-12-24 21:31 and 2026-12-25 07:19).
#3 stays open: the load test of 2026-12-25 08:17 is a FAIL. #4 stays open: no decision.

Criterion 3, ticked at the request of otgw-bench-tester (2026-12-27, 00:12, after otgw-heap had read the evidence); otgw-docs checked the raw files. Build: RC3, 2.0.0-beta.999+e3f3b88, on an OTGW32 without PSRAM. This replaces the FAIL of 2026-12-25 08:17 on beta.861.
Patch: the build log of RC3 has "AsyncTCP 7befe25 (ADR-232) and error event reserve (TASK-3235): already" and "ESPAsyncWebServer accept nothrow (ADR-393): already". "already" means that an earlier build had patched the library copy and this build recognised it.
Load: the tool of the TASK-3230 sweep (loadtest_sweep.py), 2@8 for 60 s, 3 runs on one start, 2026-12-26 23:53 to 2026-12-27 00:08. No restart (the boot count stays the same) and no bad_alloc, panic or abort in the telnet log. 1441, 1526 and 1561 of 1691, 1718 and 1758 requests got a 503; no request failed in another way.
Within 5 minutes after each run: the page loads completely, ws_clients 0, page files 0 and running REST requests 1 (the measurement itself), as before the load. Free memory: median 124600 B after each run, the same as the lowest value at rest before it (limit 124100 B). Longest time without an HTTP answer 2.9, 2.1 and 1.2 s, no ping gap above 3 s.

Limits of criterion 3: the lowest free memory was 11160 B, so memory was tight but did not run out, and the repaired path for a failed allocation was not reached in these runs; criterion 6 shows that path. After run 3 there are about 4 minutes of ping log, because the unit was then restarted on purpose. No boiler, one unit.
The first series (2026-12-26, 22:22 to 22:48) was red on memory and does not count for that: the reader of /health of the bench itself ran only after the load and takes about 7 kB, shown with a control without load. In that first series /api/v2/health gave one 503 while the page loaded; the cause is not known, and it did not come back in the repeat.
Evidence: OTGW-field-data/bench-76/2026-12-26/rc3 (e2.out, E2, ping76.log) and the build ledger of 2.0.0-beta.999+e3f3b88, lines of 00:10 and 00:13. Criterion 4 stays open: no decision.

Criterion 4, decision of the coordinator (technique, 2026-12-27, 00:17): no fixed memory floor when a connection is accepted, also not in 2.0.0.
Why: there is no defect. Without memory the unit refuses the connection and keeps running (ADR-393), and a REST request above the limit gets a 503 (ADR-300). Measured on an OTGW32 without PSRAM with RC3, 3 x 60 s, 8 clients, restcap 2: lowest free memory 11160 B, back at 124600 B afterwards, the same as at rest; no restart; longest time without an answer 2.9 s. A floor would also refuse the gateway's own web page earlier, and it needs one more patch of the library.
Not measured: more than 8 clients, and this load on an Original OTGW with an ESP32-S3 module.
Look at it again when the 20 deep memory holds on RC4 or a user show a restart or a long silence while a connection is accepted; that is then a separate task.

2026-12-27, closing check on dev cb46d74c6: the five test files, the patch scripts, nothrowNew.cpp, build.py and evaluate.py are equal to f07e5796e (git diff empty), and there all 144 tests are green: test_asynctcp_accept_patch 7, test_build 16, test_evaluate 86, test_page_and_mqtt_dead_2038 14 and test_espasyncws_accept_patch 21 (OTGW-field-data/_evidence/rc4-full/result.txt). evaluate.py --quick on 3edc3c491 (dev cb46d74c6 plus one backlog commit): 113 passed, 0 failed, 2 warnings; the second warning is a submodule that is not checked out in that clone (OTGW-field-data/_evidence/docs-done-3235-e7d74b93a/evaluate_cb46d74c6.log).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A web connection that is accepted without free memory is refused; the gateway no longer restarts on it (2.0.0-beta.861, 1cff0b0df; ADR-393 and ADR-397). #1: tests/test_espasyncws_accept_patch.py on the real function, the old code lets the error out and the patched code refuses the connection once and removes the client. #2: scripts/espasyncws_accept_patch.py, keyed by sha256; another file stops the build. #3: RC3 on an OTGW32 without PSRAM, 3 runs of 60 s with 8 clients: no restart, no bad_alloc in the log, page and counters back, free memory 124600 B as at rest. #4: decision of the coordinator, no fixed memory floor. #5: check_nothrow_new, red on the map of a build before the change. #6: test images, the old code restarted 3 of 3 times, the new code 0 of 3. The 144 tests of this change are green on the code of RC4 and evaluate.py --quick has 0 failed. Limits: in #3 the lowest free memory was 11160 B, so the failed allocation itself was not reached under load, #6 shows that path; not measured are more than 8 clients and this load on an Original OTGW; no signal from the field. The deep memory test of TASK-3231 on RC4 gave no restart, but could not hold the memory low for 60 s, so it proves nothing more here. Follow-up: TASK-3231 for the lock of a live connection. Waivers: none.
<!-- SECTION:FINAL_SUMMARY:END -->
