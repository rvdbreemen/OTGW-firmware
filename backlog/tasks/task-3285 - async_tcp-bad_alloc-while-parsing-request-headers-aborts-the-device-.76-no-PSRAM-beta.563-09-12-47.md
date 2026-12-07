---
id: TASK-3285
title: >-
  async_tcp: bad_alloc while parsing request headers aborts the device (.76
  no-PSRAM, beta.563 09:12:47)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-05T08:31:00Z'
updated_date: '2026-12-07T00:08:43Z'
labels:
  - should-have
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1259000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench .76 (no PSRAM), beta.563+81e62f1, 4-tab load, 2026-12-05 09:12:47: Exception/panic (4), task async_tcp, elf 660e9b28. Decoded in OTGW-field-data/bench-76/2026-12-05_ab_563b/crash/decode.md: abort <- std::terminate <- __cxa_allocate_exception <- operator new <- std::list<AsyncWebHeader>::emplace_back <- AsyncWebServerRequest::_parseReqHeader <- AsyncClient data lambda. A plain new in ESPAsyncWebServer's request parse fails on an exhausted heap, nothing catches the bad_alloc on async_tcp, std::terminate reboots the unit. TASK-3233 (build-time patch, lane adr300-t1) only changed the accept lambda, so this site is open. ADR-300 admission runs after header parse and cannot guard it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host or harness test fails on the old code when the allocation of a header-list node (and of the params list node) fails during request parse, and passes on the fix
- [x] #2 A fix is chosen with the trade-offs from the task notes and recorded (ADR-301-style patch, earlier admission, or nothrow allocator), without ArduinoJson and without library edits outside patch_pio_libs
- [ ] #3 On hardware (bench-tester): .76 under the 4-tab load that panicked, N series without an async_tcp panic, or a refused connection counted instead of a reboot
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Analysis 2026-12-05 09:3x (otgw-dev), code read in .pio/libdeps/esp32-combo/ESPAsyncWebServer (3.11.2) and scripts/espasyncws_accept_patch.py. VERIFIED: the stored patch (lane adr300-t1, e51179ba7, TASK-3233/3235) changes exactly one line, the accept lambda `new AsyncWebServerRequest` in WebServer.cpp, to new (std::nothrow); its BASE/PATCHED sha256 pin only WebServer.cpp. It does NOT touch WebRequest.cpp. So the header-list node `_headers.emplace_back(std::move(header))` (WebRequest.cpp:691, in _parseReqHeader) is not covered. Same for _params.emplace_back (:303, :715, :844, :845, :914, :920) and _pathParams: every std::list node allocation in the request parse throws std::bad_alloc, uncaught on async_tcp. NOT verified: how many of these sites are reachable from a normal browser request (headers: all; params: query string and form bodies), and whether String growth (Arduino String does not throw) can still return a half-built header. Heap at the crash is not in the core dump.

Options. (A) Build-time patch of ESPAsyncWebServer through patch_pio_libs, as ADR-301/TASK-3233: wrap the parse in try/catch(const std::bad_alloc&) in the AsyncClient data lambda (or in _onData), on catch abort the client and free the request. + one place covers every list node and every later `new` in the parse path (also responses), small diff; + same mechanism and sha256 pin already reviewed. - needs -fexceptions to be effective: check that the combo build has exceptions enabled (the decode shows __cxa_allocate_exception, so the runtime is there; the throw path is live). - a patch on a moved upstream file breaks the build by design (PatchError). (B) Admit earlier: refuse the connection in the accept lambda (WebServer.cpp, already patched) when the largest free block is below a floor, before any parse. + no exception handling; + cheap, one comparison; + extends ADR-300 admission to the connection level. - the floor is a guess until measured; a connection accepted just above the floor can still fail inside the parse; it lowers the chance, it does not remove the abort. (C) nothrow allocator for the lists: give AsyncWebHeader/Param lists a std::list with a custom allocator that returns NULL and aborts. + local. - does not work with std::list (a failed allocation cannot be reported through emplace_back without an exception), needs a library fork; rejected on cost. RECOMMENDATION: A, and B as a cheap second layer later if the heap log of the failing windows shows the floor is sensible. A is the only option that turns EVERY parse-time OOM into a refused connection instead of a reboot. Open before building: confirm exceptions are enabled in the esp32-combo build (grep the build flags / check sdkconfig CONFIG_COMPILER_CXX_EXCEPTIONS), otherwise A needs a different catch point. Test (AC1): host harness cuts the real parse callback or compiles a stub of AsyncWebServerRequest with an allocator that fails on the Nth list node; red on the unpatched lambda (std::terminate), green with the catch. Labelled should-have, blocker decision is the coordinator's with Robert.

Decision (Robert, interactive, after 09:36, relayed by the coordinator 2026-12-05): "Should-have, geen blocker". Fix in 2.0.0 if it fits, else 2.1.0; stable does not wait. Label should-have stays.

Plan check 2026-12-06 23:2x (otgw-dev), BEFORE any code. Correction to option A. The .76 crash (decode.md) terminates INSIDE __cxa_allocate_exception: the bad_alloc exception object itself could not be allocated, so std::terminate runs before any catch block is reached. A try/catch(std::bad_alloc) around _onData therefore does NOT remove this exact abort; it only helps when the exception object allocation still succeeds (its size is small, so a partial exhaustion, not the one seen). Option A alone is insufficient evidence for AC3. Proposed A-prime: patch WebRequest.cpp (patch_pio_libs, same hunk/sha256 mechanism as ADR-232) so _onData first checks heap_caps_get_largest_free_block(MALLOC_CAP_8BIT) against a floor and aborts the client (counted refusal) BEFORE the parse allocates; no exception needed. Catch stays as optional second layer. Floor must be measured on .76 (heap log around 09:12:47) before it is fixed. Mechanism base: e51179ba7 (TASK-3235, not on dev) is a separate file (WebServer.cpp); this patch is independent.

2026-12-06 23:5x (otgw-dev) A-prime implemented in lane lane/task-3285 (not pushed): scripts/patches/espasyncwebserver-3.11.2-parse-heap-floor.patch + scripts/espasyncws_parse_patch.py (sha256-pinned, same mechanism as ADR-232) + patch_pio_libs Patch 5. _onData(): while parse state < BODY and ESP.getMaxAllocHeap() < OTGW_ASYNCWS_PARSE_MIN_BLOCK (2048 B) -> otgw_asyncws_parse_refused++, abort. A body in progress (upload) is never cut. Evidence AC1: tests/test_espasyncws_parse_heap_floor.py compiles the REAL _onData() slice; 7 tests OK in 48.5 s: Contract green on the patched file, SelfCheck red on plain 3.11.2 (reverse patch, 'no terminate' fails), mutant floor 100 B red, HashGate 4 cases. Evidence file OTGW-field-data/_comms/3285_t1.txt. evaluate --quick Failed 0. FLOOR: 2048 is a GUESS bounded by data: hd_min_max_block on .76 = 1332 B at the lowest survived point (counters_2_after_tabs3.json), so a floor of 2048 will also refuse requests the unit used to survive at its low points; those are now refused connections (browser retries), counted in otgw_asyncws_parse_refused. NOT covered: POST body parameter parsing (_parsePlainPostChar) and response allocations; only line/header/query parse. NOT verified: real heap behaviour; AC3 needs a build and the .76 4-tab load. The counter is not yet wired to restgate/health (needs a src/ change + bump + build); decide at build time.

2026-12-07 01:1x (otgw-dev): gates on lane HEAD 28ea37518 (beta.560, rebuilt later as 564). Host test tests/test_espasyncws_parse_heap_floor.py 8 tests OK (red on plain 3.11.2 via reverse patch, mutant floor 100 B red, CounterWiring). evaluate --quick Failed 0 (before rebase). Full run_tests --changed: 234 PASS, 0 FAIL, 1 TIMEOUT (tests/test_remote_telemetry_optin_state.py at 601 s under load while 2 llama-servers ran); stopped by me for memory, rest of the suite not run to the end. Rerun of that one test alone after the build: Ran 22 tests in 363.9 s, OK (OTGW-field-data/_comms/3285_optin.txt). Early build beta.560+28ea375 esp32-combo: Build completed successfully, exit 0, patch_pio_libs 'parse heap floor (TASK-3285): applied', .ino.bin 2287504 B (beta.558: 2287280, +224 B). NOT the bench artifact. Not verified: real heap behaviour of the refusal, floor 2048 B is a guess (.76 lowest surviving block 1332 B), counters vs page-seen 503s.
<!-- SECTION:NOTES:END -->
