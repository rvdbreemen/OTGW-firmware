---
id: TASK-3710
title: >-
  Unit without PSRAM: a web page load takes nearly all free memory, and the unit
  can be silent for minutes
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T12:28:08Z'
updated_date: '2026-12-29T19:43:58Z'
field_updated_at:
  content: '2026-12-29T19:43:58.117Z'
labels:
  - bug
  - heap
  - webui
  - stability
  - otgw32
milestone: m-4
dependencies: []
priority: high
type: bug
ordinal: 3681000
workflow_history:
  - at: '2026-12-24T01:23:49Z'
    checked: {ac: [5, 6]}
  - at: '2026-12-27T00:26:28Z'
    checked: {ac: [7]}
  - at: '2026-12-28T19:28:37Z'
    checked: {ac: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On a unit without PSRAM (OTGW32) one load of the web page can take the free heap from more than 20 kB to about 1 kB. Then answers fail or are cut off, and the unit can lose the network for minutes. This is not caused by the MQTT rule of ADR-368: beta.723, which does not have that rule, does it too.

Measured on bench unit .76 (22 December 2026):

| Boot | Version | Situation | Lowest free heap | Seen |
|---|---|---|---|---|
| A723_b1, b3, b4 | 723 | page loads repeated for more than a minute | 1256, 1096, 716 B | |
| K723_b2 | 723 | the same, plus one health request per second | 1156 B | network silence |
| S731_b2 | 731 | one page load right after the restart | 1160 B | one request without an answer, one 503 |
| T731_b1 | 731 | one page load while the MQTT broker stands still | 1292 B | |
| T731_b2 | 731 | the same | 572 B | no ping, web page or telnet for 160.7 s |

| S731r_b3 | 731 | normal restart, normal broker, one page load | 1868 B | no HTTP answer for 237.8 s; ping did not come back after the restart until the end of it |

None of these boots crashed.

S731r_b3 stayed above the limit of 1600 B and was silent all the same. So this task covers the silence too, and a memory limit alone may not cure it. Its silence may have begun when WiFi came up, before the page load.

Robert, 2026-12-22 (interactive, between 12:55 and 13:23, relayed by the coordinator): "A. In 2.0.0, stable wacht (Recommended)". So this task blocks the stable release.

What T731_b2 shows per second: when the page load began, free heap fell by 18.6 kB within one second, while two connections more were open and two were sending. For the next 45 s the samples were between 6.7 and 16.3 kB, with a largest block of 3184 B at most. The silence went on after the memory had come back to 34.9 kB, and ended with a WiFi drop (reason 16), as in TASK-3704.

From a tester: the USB log of a wired OTGW32 has 636 failed writes of web answers in seven bursts, between 312 and 451 s after the boot. The tester was browsing the web UI. The version is not in the log; the unit reported beta.706 earlier that day. The log gives no heap values. It does not show a link with the hang of TASK-3628.

What the source shows (read by otgw-dev-2 and the architect, not measured):

- An answer that uses the growing buffer (`AsyncResponseStream`, `cbuf::resize()`) needs the old buffer, the new buffer and a copy at the same moment. When that fails the browser gets a 200 with cut JSON, because the return value of `write()` is ignored (`jsonEmit.h:15`).
- `settings`, `device/info` and `graph/history` are sent in pieces and do not have this. `otmonitor`, `ot-support` and others do.
- One REST request is always admitted when none is running, whatever the free heap is (ADR-300, `restAPI.ino:120`).

Not known: what holds the memory. Candidates are the send buffers of the open connections, the web file being sent, the growing answer buffers and the WebSocket. In S731_b2 no file was being sent at the lowest sample, so a limit on REST requests or files alone may not be enough. That is why the measurement comes first.

Sources and remarks:

- Sources: `OTGW-field-data/bench-76/gate726/` (raw logs hold addresses and a user name, keep them local), `_comms/task-3200-gate/t-runs-723.md`, `_comms/task-3200-gate/dip-compare-723-731.md`, `_comms/usb_log_wired_unit_2026-12-22.md`.
- The T runs on 723 are still to come. They show whether 723 drops as low with a broker that stands still.

Related: TASK-3704, TASK-3299, TASK-3375, TASK-3628.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A measurement on a unit without PSRAM names what holds the memory during a page load: bytes per holder at the lowest point, adding up to at least 80 % of the drop, in at least 3 page loads. Reading the source alone is not enough.
- [x] #2 The notes compare at least two ways to limit it, with the measured gain and what the user notices. The choice is recorded. A change of ADR-300 gets its own ADR.
- [x] #3 With the chosen limit, three loads (S: one page load right after a restart; A: page loads repeated for more than a minute; T: one page load while the MQTT broker stands still) each keep the lowest free heap at or above a limit that is written down before the first run. The old build goes below that limit in the same series.
- [ ] #4 No web answer is sent as a 200 with cut content. When memory is short the browser gets an error that it can retry, and the page loads completely in the end. For files and answers sent in pieces this also holds when the browser can see that the answer is broken and tries again until the page is complete; short answers keep the text above. A test shows this red on the old code and green on the new.
- [x] #5 The firmware counts cut web answers and records route, free heap and largest block per cut answer, readable in device info or the log. A test shows the count on a forced failure.
- [x] #6 The page load on a board with PSRAM does not get slower: the same load on .63 before and after, with the spread.
- [x] #7 The silence is handled: the notes name its cause from a measurement, or show with TASK-3704 that it is a separate fault that is followed there. They give the number of boots with a silence of 10 s or longer before and after the change, in the same series. No silence after the change is not a proof by itself.
- [ ] #8 Fix: measure what holds the memory during a page load on a unit without PSRAM (bytes per holder at the lowest point, adding up to at least 80 % of the drop, in at least 3 page loads), compare at least two ways to limit it with the measured gain and record the choice, then the three loads (S, A, T) keep the lowest free heap at or above the limit written down before the first run with the old build below it in the same series. AC4 (cut answers) stays open as the fix AC.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22, otgw-architect: the T runs on 723 are done (unit .76, run by otgw-bench-tester, raw files OTGW-field-data/bench-76/gate726/T723_b1.json to T723_b3.json). Lowest free heap 3300, 520 and 5656 B; 731 had 1292 and 572 B. No crash, and no silence after the page load on 723. So 723 also drops below 1600 B with a page load while the broker stands still.

Where the low value comes from: away from the page load the lowest free heap during the stall was 20424 to 27156 B on 723, and 17364 and 19840 B on 731. In T723_b1, T723_b2 and T731_b1 the low value was first seen in the sample at the page load. In T731_b2 it was first seen after the silence that began at the page load.

Limits of these runs: in T723_b3 the stall began before discovery had started (1270 bytes sent, against about 33000 in the others), so only two 723 boots are the same situation. Which version drops lower is not decided. Free heap 90 to 120 s into the stall, median per boot: 723 30052, 24580 and 30402 B, 731 24368 and 25214 B. By the rule fixed in t-runs-723.md this is not separated.

2026-12-22, otgw-architect, correction of the count of silences: one more was found in the logs. A1_731_b7 (beta.731, normal load boot, series of 20) gave no HTTP answer for 12.6 s, from about 2 s into the load, and ended with a WiFi drop, reason 16, like the long ones. So beta.731 had a silence in two normal load boots (A1_731_b7 and S731r_b3) and in one with a stalled broker (T731_b2). In the 20 + 20 boots of the comparison this is 1 of 20 for 731 and 0 of 20 for 723, which does not separate them. Lowest free heap in A1_731_b7: 3748 B.

All ten WiFi drops of .76 on 22 December lie on one raster of 300 s, which fits the renewal of the group key by the access point. The renewal ends a silence, so its length says nothing about how bad the fault is. Details and the next measurement: TASK-3704.

Relation to TASK-3704 (otgw-architect, 2026-12-22 evening, existing logs only). A lead from one boot, not a cause: in T731_b2 the silence starts with a fault in sending, while receiving still works. The unit also stays silent after free heap has come back (34.8 kB free in the last 28 s of T731_b2, 24 kB or more in the kept part of K723_b2). So a repair of the memory use may leave the silence; the criterion about the silence needs its own evidence.

At the WiFi drop that ends the silence about 11 kB comes free within one second (T731_b2 11472 B, K723_b2 11024 B). Who held it is not known; frames that wait in the WiFi driver would fit. For the first criterion a bench-only image is planned that records per caller which live blocks exist at the lowest point; the totals per second that we have now miss that point.

2026-12-23, otgw-dev-2 (lane/task-3710): claimed for the two firmware parts of AC4 (buffered answers, small answers) and AC5 (the counter). Host tests first, no build and no push yet. It does not land before the run for AC6 (before the change, unit .63). What must be built per criterion, with file:line: OTGW-field-data/_comms/task-3710-build-list_2026-12-23.md.

2026-12-23, otgw-dev-2, checked by otgw-architect: TASK-1162 (archived, October) measured a silence with the same signature on the OTGW32: nothing arrived for 165 s, allocations of 2312 B kept failing, 23.6 kB stood still in the send queues, and it ended with a WiFi drop, reason 16. It is not a proven same cause: in T731_b2 there was 34.8 kB free with a largest block of 9.7 kB in the last 28 s, and the unit was still silent.

What October says about ways to limit the memory (AC2): a cap of 4 sending connections gave no silence in 6 of 6 runs as a test variant, and 0, 7.2, 0, 0 and 0 s in five runs as built (ADR-188). A send buffer cap per connection was not reliable (6.2, 176.7 and 0 s). Refusing new requests below an 8192 B block was not shown to help (one run, 11 s against 7 s without it).

2026-12-23, otgw-heap: what beta.750 changed for the memory, and what it did not.

Changed (TASK-3690, 8382571d0): a board without PSRAM creates the webhook task (8192 B stack plus queue) only when the webhook or the weather fetch is on. Both are off by default. Measured on .76, both off:
- 6 minutes after start: internal free heap 48384, 44968 and 45004 B on beta.745 against 34344 and 34360 B on beta.736. Difference of the medians 10652 B. Largest block 31732 B against 22516 and 21492 B.
- One hour with one web page open, one run per build, 120 samples each: median free heap 45900 B on 750 against 35896 B on 736, median largest block 31732 against 12788 B. Lowest free heap since the start 10232 B against 2304 B. 503 answers 0 against 1; MQTT down in 0 against 38 of the 120 samples.
Limits: with the webhook or the weather on, this gain is gone. One run per build does not show what caused the lowest values or the MQTT losses. An hour on beta.745, which has the same change, went down to 4504 B, so the deep drops can still happen.

Not changed: the code of GET /api/v2/otgw/ot-support is the same in 736 and 750 (restAPI.ino:980-1019 at 16e6e0871). It builds the whole answer in one growing AsyncResponseStream, with up to 256 message ids. The web page asks for it when the OT Support tab opens (v2.js:2508) and once 2.6 s after every page load (v2.js:11154), in both versions. So beta.750 is no fix for this task; it only leaves more room.

Reports from the field exist for this task; the details are kept in the local evidence folder and are not quoted here.

Reading, not proven: when the buffer cannot grow, every small write after that fails and logs a line, and the browser gets a cut answer. An empty OT Support tab fits that. Not known: which request gave the lines, the free memory at that moment, and why this request takes more than a second.

Bench: OT Support opened five times on .76 with a USB log, once on 736 and once on 750, gave no such line and no 5xx on either build. So the fault is not reproduced here, and whether 750 has fewer of these lines is not shown. For AC4 and AC5 the bench needs a run with little free memory or a forced failure. The long request is a second symptom of the same route: measure it when the answer is changed to pieces (jsonChunked.h).

Sources, local: OTGW-field-data/soak-cmp/736 and 750, bench-76/c3690, soak-745, and the two field data notes of 22 and 23 December in _comms.

2026-12-23 otgw-docs: AC4 extended, Robert, interactive 11:42: "Ja, dat telt ook (Recommended)". Old text: "No web answer is sent as a 200 with cut content. When memory is short the browser gets an error that it can retry, and the page loads completely in the end. A test shows this red on the old code and green on the new.".

2026-12-23 (otgw-dev-2), size limit of /api/v2/device/info: in the beta.767 ELF the snapshot DeviceInfoSnap is 3272 B. With the send buffer (2872 B) and the margin (1024 B) that is 7168 B, exactly the limit of the static_assert in restAPI.ino (TASK-3652): 0 B left. In beta.736 it was 3152 B, 120 B left. A new field in state or in the snapshot stops the build unless it falls in an existing gap. Raising the limit needs a measurement, because some boots have a largest block of only 7668 B.

The three counters of this task (iWebCutCount, iWebCutLastDramBlock, iWebCutLastFree) fall in the 2-byte gaps at offset 82, 106 and 170 of HeapDiagSection, read with gdb ptype /o from the beta.767 ELF. So the snapshot should not grow; the build has to confirm it.

State of the code: three commits on lane/task-3710 (head 8b00c7738), not on dev, never compiled for the board, and the tests of the current commits have not run. By reading only: a trial merge with beta.767 has no real conflict (version lines only), and all 41 places that open a buffered answer handle the case without memory. The list of tests to run is made from the changed functions and files: 42 files before the build plus 5 extra ones, 147 more before the push.

AC4 for files, by reading only. A file is not cut because of short memory: when there is no memory for the send buffer, ESPAsyncWebServer 3.11.2 waits and sends the rest later (WebResponses.cpp:445). A language file that breaks off is asked a second time, and settings-help.json is asked again at the next opening. The page itself is one file with its scripts and styles in it (v2.html.gz), so nothing in it can ask for it again: when the connection breaks halfway, the user has to reload. This case is not covered by the code (agreed with the coordinator, 2026-12-23 11:57: no code now, measure it). The bench run, with its limits written down before it starts: at least 60 pages that began to arrive, over at least 3 boots (fewer is incomplete, never a pass), first on beta.767 and then on the 3710 build, 0 pages broken halfway. The function that sends the page is the same in both, so no difference is expected; the run shows whether the page breaks at all.

Not in RC1: a known issue there. The bench measurements come before the stable release.

2026-12-23, otgw-heap, audit finding heap-peaks-1: ot-support builds its answer in the growing buffer. For the 91 rows of a tester capture the body is 10167 B and the peak about 30.5 KB (old ring, new ring and a copy together), against about 3.1 KB when sent in pieces: 27.4 KB less on a board without PSRAM. Sending in pieces needs a copy of the six 32 B bitmaps in the closure first. Bench unit .76 has a small answer, so measure with a filled message list. Source: memory audit of build 767, OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Calculated, not measured.

2026-12-23, otgw-heap, audit finding heap-peaks-2: boiler-support has the same growing buffer, about 12 KB less peak when sent in pieces (freeze both bitmaps, 64 B). It is asked when the Statistics tab opens, not on a page load. The file list only needs a size up front, not pieces, because a directory can change between two pieces. Source: memory audit of build 767, OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Calculated, not measured.

AC5 bench (otgw-bench-tester, 2026-12-24, 2.0.0-beta.783+43f9f58, .76 without PSRAM and .63 with PSRAM): forced cut with the debug flag restcut, 6 of 6 on each unit. Each time hd_web_cut went up by 1, hd_web_cut_last_free and hd_web_cut_last_dram_block were filled, and telnet showed one line with route, free heap and largest block. The limit was 5 bytes for /otgw/ot-support, because that answer is 13 bytes without a thermostat and boiler, and 1000 bytes for /filesystem/files.

AC6 bench (otgw-bench-tester, 2026-12-24, .63, 13 loads each): complete page load on 783 median 1.17 s, spread 0.99 to 3.12 s; on 750 (22 December) median 1.44 s, spread 1.11 to 2.77 s. Not slower by the limit written down before (median not above 2.77 s). Between 750 and 783 lie more changes than this task.

AC4 bench part (otgw-bench-tester, 2026-12-24): the forced cut gave 503 with Retry-After and then a 200 with valid JSON, 12 of 12 on two units; the page asked again and filled without a reload, one run per unit. The page itself arrived complete in 96 of 96 requests on .76 (3 boots) and 13 of 13 on .63; on 774 it was 108 of 108, so this shows no difference between the builds. Not tested on a unit: large answers in pieces (settings, device/info, sat/status, debug, graph history) when memory runs out.

AC4 host test (otgw-dev-2, 2026-12-24), tests/test_rest_cut_answer_3710.py: red on the old code (13d4f4bae and the RC1 sources; for example 2292 of 2422 runs of a 6 kB answer ended as a cut 200), green 14 of 14 on bb47fbc27. The files in src/ of bb47fbc27 are identical to those of the benched build 43f9f584f. This test covers the answers that are built whole in memory.

AC4 web page (otgw-webui, 2026-12-23, entered again by otgw-dev-2): the page asks a GET again after a 503, a network error or a body that cannot be read or parsed; other methods go out once. 8 of 16 cases red on origin/dev of that day, 16 of 16 green with the change. The ot-support list is not asked again by itself; it has a Try again button (18 of 18 green). Not covered: valid JSON with a hole in it, the page file itself breaking off, FSexplorer.html, static files, a real browser.

AC4 stays open for one part: answers sent in pieces (settings, device/info, sat/status, debug, graph history) when memory runs out halfway. That the browser then sees a broken answer is known from reading the library only; there is no test and no bench run for it. The host test of TASK-3788 runs the library code with memory that runs out during an answer in pieces; it is the next evidence for this part.

2026-12-24 (otgw-dev-2): that the web page asks a cut or refused answer again is tested on the host and in one bench load per unit with a forced cut. How it behaves while memory is really short is only read in the code (data/v2.js, fetchWithRetry: one after the other, after 0.4 and 0.8 s, never more requests at the same time); no bench run covers it.

2026-12-24 (otgw-dev-2), low heap of 4428 B on .76 in the third restart with 783, from the logs: two low points within one second while the page file (181,854 B) was being sent, no cut answer, all requests around it answered with 200. What held the last 8 to 10 KB is not known. Earlier restarts on the same unit with the same requests: 723 716 to 11,096 B (39 restarts), 731 1160 to 8476 B (33 restarts), 774 9232 to 14,004 B (3 restarts).

2026-12-26, otgw-dev, criterion 4, the part about answers sent in pieces, test only: tests/test_rest_pieces_no_memory_3710.py, 9 tests. Memory is refused at every allocation of an answer of about 8 KB, once, for good or until a later round, with three sizes of the TCP window. The browser gets the complete answer or a connection that is broken off, never a closing piece after wrong content. After one refused allocation the library asks again in the next round and the answer arrives in full. Red on 914e28fa8, the code before the repair of beta.808, in exactly two tests: the settings answer with a WiFi name of 15 characters or more, and a value that needs memory for each piece. Criterion 4 stays open: when there is no memory for the answer object itself, at the start, nothing catches that; it is counted in the output of the test (start=) and belongs to TASK-3226. Not reached: lwIP, the real heap, a real browser. No tick in this note.

2026-12-27, bench, an OTGW32 without PSRAM on WiFi, same load script on both builds. Old build beta.723+35c7628 (part G): 1 start, silent for 135.2 s, from 23.9 s after the start; ping gone from 00:14:49 to 00:17:04; lowest free heap 844 B; no restart, no crash log. RC3 2.0.0-beta.999+e3f3b88 (part A): 10 starts, longest silence 1.1 to 1.2 s, lowest free heap 64732 B. Control on RC3 without page or load (part B): 5 starts, longest silence 1.0 to 1.1 s, lowest free heap 100412 B. So starts with a silence of 10 s or longer: 1 of 1 before, 0 of 10 after.

Limits of this series: one start on 723, with one WiFi loss in that same start; only the app of 723 was installed, on the file system of RC3; one unit. The cause of the silence is not proven: no measurement names the layer that stops. The lowest free heap is much higher on RC3, but that the memory is the cause is a reading, not a measurement. No field signal is part of this.

Evidence: OTGW-field-data/bench-76/2026-12-26/rc3 (ab13.out, part2.out, part3.out, g.out, folders A, B, G, ping76.log) and the ledger _builds/2.0.0-beta.999+e3f3b88.md.

The silence is a separate fault that is followed in TASK-3704. #3 stays open until the same loads have run on RC4.

Asked by otgw-heap, agreed by the coordinator (2026-12-27, 00:20); otgw-docs compared the figures with the raw files.

2.0.0 gate 2026-12-28 (otgw-docs): In Progress, AC #1 to #4 open. Partial repairs shipped in RC3 to RC5 (no 200 with cut content, page asks again; CHANGELOG names TASK-3710 four times). Class c for #1 to #3 (measurement that names the holders and the chosen limit). #4 has evidence in the RC5 round and notes but the AC text asks for a test red on the old code and green on the new; check before ticking. Recommended: keep the Known issue and move to 2.0.1, or Robert waives #1 to #3. Owner otgw-heap and otgw-webui. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

Waivers after Robert's answer, DM 1587189956592279563, 2026-12-28 ~20:25 (laptop clock), verbatim: "Yes, waive these issues and move to 2.0.1". Waived for 2.0.0: AC #1, #2, #3. Risk that stays: loading the web page on a board without PSRAM can still use almost all free memory and cause refused or empty answers. Follow-up: 2.0.1 (this task in milestone 2.0.1).

Waiver AC1 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "A measurement on a unit without PSRAM names what holds the memory during a page load: bytes per holder at the lowest point, adding up to at least 80 % of the drop, in at least 3 page loads. Reading the source alone is not enough."

Waiver AC2 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "The notes compare at least two ways to limit it, with the measured gain and what the user notices. The choice is recorded. A change of ADR-300 gets its own ADR."

Waiver AC3 (Robert, DM 1587189956592279563): "Yes, waive these issues and move to 2.0.1" for "With the chosen limit, three loads (S: one page load right after a restart; A: page loads repeated for more than a minute; T: one page load while the MQTT broker stands still) each keep the lowest free heap at or above a limit that is written down before the first run. The old build goes below that limit in the same series."

2026-12-29 otgw-docs re-scope for 2.0.1: the ticked ACs above were waived FOR 2.0.0 and deferred to 2.0.1 (Robert, DM 1587189956592279563 / interactive 22:30: waived for 2.0.0 and moved to 2.0.1); the fix is required in 2.0.1 (Robert 2026-12-29: fix all tasks in this release). New explicit fix ACs added below; the old waived ACs stay ticked with the waiver text.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
