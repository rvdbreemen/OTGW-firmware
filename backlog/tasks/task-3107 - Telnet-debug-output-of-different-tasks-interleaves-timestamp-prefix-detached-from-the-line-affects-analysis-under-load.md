---
id: TASK-3107
title: >-
  Telnet debug output of different tasks interleaves (timestamp prefix detached
  from the line), affects analysis under load
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-26T16:24:00Z'
updated_date: '2026-12-07T11:14:13Z'
labels:
  - debug
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1031000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in the TASK-3104 sweep on .63 (beta.453+564ac47), bench-tester 17:18 2026-11-26. Under REST load the telnet log holds lines whose timestamp prefix sits at the end of another task's line (example: the prefix of '[restgate] seq=225' at the end of a processAPI/webConnCapExceeded line). async_tcp (processAPI debug lines) and the loop task (restGateLogTick) write to telnet at the same time; the prefix (_debugBOL) and the body (Debugf) are separate writes (debugStuff.h:87), so a line from another task can land in between. Effect: tools that parse the prefix miscount (series 2 first analysis: 1087 of 1758 lines intact, false 'loop slip'). Not a firmware behaviour risk; it affects every telnet analysis under load. Evidence: OTGW-field-data/bench-63/2026-11-26_rest-study/sweep_ble_off/ telnet.raw on the NAS (runs/sweep2), analysis_series2_ble_off_v2_by_seq.txt.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A reproduction with the load tool (sweep_tools/loadtest_rotation.py, offered 8) shows detached prefixes in telnet.raw on the old code, counted (intact lines / all seq)
- [ ] #2 The writer paths are named with file:line (which tasks write telnet, and where prefix and body are split)
- [ ] #3 A fix with a per-line lock or a single writer, only if cheap (no blocking of async_tcp, no String in hot paths, ADR-180), or a written reason why not
- [ ] #4 The same reproduction on the fix shows 0 detached prefixes; a host test where possible
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan v2 (coordinator 18:5x, replaces the mutex idea): NO lock. (1) New helper _debugLinef_P(fn, line, fmt, ...) in debugStuff.ino: format prefix + body into ONE bounded stack buffer (384 B, body keeps the 319-char limit semantics, truncation marker unchanged) and hand it to debugTelnet.print() ONCE; DebugTf/DebugTln call it (Tln appends CRLF in the same buffer); DebugT stays two-part (16 sites, listed limit). (2) Prefix without function-statics: tz/second cache moves out of the shared statics into per-call locals; cost of ZonedDateTime per line under bMQTTGate to be measured on the bench before the cache question is closed (risk named). (3) A lock is discussed with the coordinator only if the host test still shows split lines. (4) Host test first, red on the old macros: two threads write tagged lines, count lines where prefix and body tags differ. (5) No firmware build until the coordinator bundles it with the next test build; AC1 load run on .63 asked via the coordinator after series 4 (~19:30).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-27 moved to milestone 2.1.0 by the coordinator's decision (D12): analysis noise only, no behaviour risk; plan v2 exists, no commit on origin/dev.

2026-12-07 12:5x (otgw-dev), RESTART DECISION: the 26 Nov lane (lane/ba-3107, 9e8bd7f52) could not be restacked: debugStuff.h/.ino changed in 12 commits on origin/dev since (remote telemetry tee, X variants, one-call-per-site). Fresh implementation on origin/dev 9d4421be7. RED on the CURRENT code: tests/test_debug_line_atomic_3107.py (real debugStuff.ino + real Debug/Debugln/Debugf/DebugT/DebugTln/DebugTf macro text, shipped config HAS_REMOTE_TELEMETRY 1, atomic telnet write stub, tee stub, 4 threads x 4000 lines): 'intact 5645-5926, split or garbled 10074-10355, of 16000' (two runs), 4 of 6 tests FAIL (also: a printf body longer than 319 chars is cut and LOSES its CRLF, the next prefix glues onto it; one line = two telnet writes). GREEN on the fix: 'Ran 6 tests OK', 'intact 16000, split or garbled 0, of 16000', one telnet write per line (16006 writes for 16006 lines), recorder hooks unchanged in count (16006 Bol, 8002 Printf), exact bytes of the short forms (prefix + body + CRLF, DebugTln() = prefix + CRLF). Fix (debugStuff.ino only, header untouched): _debugPrefix() builds the prefix into the caller's buffer (the old function statics _bol/cachedPrefix shared by every task are gone; the per-second cache stays behind a portMUX copy section of a few bytes, refresh work outside it); _debugTfX and a new _debugTlnLine send prefix + body from ONE 384 B stack buffer with ONE debugTelnet.print(); a longer line is cut at the buffer end with the marker '~' and, when the format ended with a newline, CRLF; the recorder gets remoteTelemetryBol + remoteTelemetryPrintf (tokens, 'truncated' flag) exactly as before, DebugTln text goes to remoteTelemetryRecOnly (recorder only, telnet gets the single line). DebugT/DebugTX stay prefix-then-body (the caller prints the rest later). Test follow-up: tests/test_remote_telemetry_record_only.py asserted the old text 'debugTelnet.print(_bol)'; updated to the new local name and extended to _debugTfX (follows the code). NOT verified yet: stack depth on the device (build + frame sizes from the ELF next), bench (telnet with all flags + REST load + remote telemetry stream, decode before/after), real AsyncSimpleTelnet.

2026-12-07 13:1x (otgw-dev), STACK ANALYSIS (coordinator condition a), numbers from the beta.574+831b2ae ELF (kept in OTGW-field-data/_builds/img_574_831b2ae) = the OLD debug code. Method: Xtensa 'entry a1, N' is the first instruction of every function (3 bytes 36 xx yy: frame size = 8 * (yy<<4 | xx>>4)); decoded by hand from the raw bytes because the disassembler printed them undecoded. OLD frames: _debugVPrintf 400 B (buf[320] + saved registers), _debugBOLX 112 B (plus the 160 B function static _bol, not on the stack), _debugTfX 80 B, _debugPrintf_P 80 B, _debugTln(F) 32 B. So the old DebugTf peak = _debugTfX 80 + _debugVPrintf 400 = about 480 B plus vsnprintf internals (the prefix function ran BEFORE the body and returned: not nested). NEW (from the source, NOT yet measured on the ELF: the new numbers need the build, so they come with the bench build): _debugTfX holds ln[384] and calls _debugPrefix (pre[35], TimeZone copy, ZonedDateTime, timeval, about 100-150 B) while ln is live, so expect about 384 + 100 + 150 = 630-650 B peak, i.e. +150 to +170 B over the old 480 B; no new heap, no new static (the old _bol[160] static, cachedPrefix and tz statics are gone/reduced to the snapshot). CALLER CLASSES with configured stack (grep of the source): loop task (Arduino default), async_tcp 16384 (platformio.ini CONFIG_ASYNC_TCP_STACK_SIZE), webhook task 8192 (webhook.ino:330, 10 Debug lines), telemetry task 10240 (RemoteTelemetryDevice.h:227, 21 sites), fswriter 5120 (fsWriter.ino:128, 2 sites), picSerial 4096 (OTGW-Core.ino:944: picSerialTaskBody itself has NO Debug call, only its creator does), IPC tasks 1280 B (ADR-225): no Debug* call exists in the IPC context (espipcstack.c is C, IDF esp_ipc code only; the tasks are not ours); heap-diag already reads their stack high-water (hd_ipc0_stack_min 428 / hd_ipc1_stack_min 340 on .76). Conclusion until the ELF is measured: +150-170 B is small against 5120-16384 B stacks; no caller class below 4096 B calls Debug*. TO MEASURE after the build: new frame sizes of _debugTfX/_debugPrefix/_debugTlnLine from the ELF with the same method. Test follow-up (coordinator note): tests/test_remote_telemetry_record_only.py asserted the old text 'if (telnet) debugTelnet.print(_bol);'; that is an EXPECTED TEXT CHANGE (the prefix buffer is a local now), not a weakening: the new test asserts the same property for _debugBOLX (print gated by telnet, remoteTelemetryBol) and STRICTER for _debugTfX (one print of the single buffer gated by telnet, remoteTelemetryBol and remoteTelemetryPrintf both present); mutant: removing 'if (telnet)' from the new _debugTfX line makes the assertion red (checked by the text match, not by a run).

2026-12-07 12:2x (otgw-dev), BUILD beta.577+ed0a2f4 (wt-3107 HEAD ed0a2f4c8, code commit fa3af013e, base origin/dev 54955e300): 'Build completed successfully!', exit 0, 4x 'Successfully created ESP32S3 image', fresh mtimes 12:12, .ino.bin 2289008 B (574: 2288512, so +496 B flash). Artifacts copied to OTGW-field-data/_builds/img_577_ed0a2f4/ with SHA256SUMS.txt. MEASURED FRAMES from the 577 ELF (Xtensa entry a1,N decoded from the raw first word; same method as the 574 ELF): NEW _debugTfX 528 B (old 80), _debugPrefix 160 B (new function), _debugBOLX 160 B (old 112), _debugVPrintf 400 B (unchanged, still used by DebugT/DebugTX paths), _debugTlnLine 464 B (LTO name _ZL13_debugTlnLine...lto_priv, new), _debugTln(F) wrapper 32 B (unchanged). PEAK STACK PER CALL (frames on the call chain, without vsnprintf/print internals that both versions have): DebugTf OLD 80+400 = 480 B, NEW 528+160 = 688 B (+208 B). DebugTln OLD about 32+112 = 144 B (prefix function, then print), NEW 32+464+160 = 656 B (+512 B). My earlier estimate (630-650 B for Tf) was 40-60 B low: the real Tf peak is 688 B. Smallest configured stack of a task that calls Debug*: fswriter 5120 B (2 sites), webhook 8192, telemetry 10240, async_tcp 16384; loop task Arduino default 8192; picSerial 4096 has no Debug call in its body; IPC 1280: no Debug*. So the worst-case added depth +512 B is about 10 % of the smallest user stack (5120): acceptable on paper, but it is a paper number: the real stack high-water of fswriter/webhook/telemetry with the 3107 build is read by the bench (hd_ stack fields / helperStuff fswriter hwm) and compared with 574.
<!-- SECTION:NOTES:END -->
