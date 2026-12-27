---
id: TASK-3755
title: >-
  Test builds: diagnostic buffers only when they are used, about 4.8 KB internal
  RAM
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-23T13:01:28Z'
updated_date: '2026-12-27T15:18:11Z'
field_updated_at:
  status: '2026-12-27T08:29:40.455Z'
  assignee: '2026-12-27T08:28:15.172Z'
  content: '2026-12-27T15:18:11.176Z'
labels:
  - heap
  - diagnostics
milestone: 2.0.0
dependencies: []
ordinal: 3714000
workflow_history:
  - at: '2026-12-27T08:29:40Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T10:18:12Z'
    checked: {ac: [1]}
  - at: '2026-12-27T10:18:15Z'
    checked: {ac: [3]}
  - at: '2026-12-27T10:18:18Z'
    checked: {ac: [4]}
  - at: '2026-12-27T10:21:58Z'
    checked: {ac: [6]}
  - at: '2026-12-27T12:51:55Z'
    checked: {ac: [5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Prerelease builds only, no gain in a stable release: g_restRows 2828 B on demand, the heap-hold table 1020 B as a list inside the held blocks, g_tcpRing samples 956 B smaller. Separate point, all builds: the connect trace tables sConnProbe and sConnTrace, 992 B, are a bench criterion of ADR-265, so removing them needs an amendment. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Null checks at all four users of g_restRows, with a test
- [ ] #2 The diagnostics give the same output as before when switched on, except the fields rmax_n1_p95, dur_p99_ms and life_p99_ms, which go
- [x] #3 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [x] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
- [x] #5 The connect trace tables of the MQTT connection (sConnProbe and sConnTrace, 992 B, all builds) take memory only while the measurement runs, with the same output as before. It is a separate commit, and it is taken out again when Robert does not accept its ADR
- [x] #6 The gain in internal memory is measured for each commit apart, before and after on the same base, not only computed. A commit without a measured gain is not merged
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.

Keep the 512 B rring until TASK-3692 AC3 is closed; g_tcpRing (480 B) can go without loss.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

Milestone 2.0.1 to 2.0.0, for RC5. Robert, typed in the otgw-heap session, 2026-12-27, 09:15: "Voer voorstel 1, 2 en 3 uit. En taak 3755. Allemaal een RC5. Dus ja, ga je voorstellen uitwerken." Confirmed interactively in the coordinator session, 09:17: "Ja, 1+2+3 in RC5". The option said: RC5 comes about 1 to 2 days later (an estimate), the three stable days start after that, about 19 kB gained. Before that, 09:15 in the coordinator session: "1b: alles, ca. 3 kB"; that option named the loss: p95 and p99 per route go from the debug view.

What proposal 1 of the memory report of 2026-12-27 says: g_restRows without the three measuring series saves 2560 B (rmax_n1_p95, dur_p99_ms and life_p99_ms go from the restgate debug route; counts and maxima stay). g_tcpRing at 10 B per sample saves 480 B. Together 3040 B, prerelease builds only, computed. TASK-3692 is Done, so the 512 B rring need not be kept any more. Two points: criterion #2 asks for the same output as before, and that does not hold for these three fields; its text needs a decision of Robert. And the connect trace tables sConnProbe and sConnTrace (992 B, ADR-265) have no decision yet.

Robert, interactive in the coordinator session, 2026-12-27, 09:26, on the text of #2: "Ja, behalve die drie velden (Recommended)". Old text: "The diagnostics give the same output as before when switched on"

Plan of otgw-heap, 2026-12-27, 09:29, for the connect trace tables sConnProbe and sConnTrace: they are not removed, but live on the heap only while the measurement runs, with the same output, so the bench criterion of ADR-265 keeps working. That saves 992 B of static RAM in every build (computed). It departs from ADR-053 (fixed buffers), so it needs an ADR of its own that Robert accepts first; otgw-heap writes it as Proposed. Robert has not decided on this part yet.

Robert, interactive in the coordinator session, 2026-12-27, 09:30, on the connect trace tables (memory only while the measurement runs, same output, a new ADR because it departs from ADR-053): "Ja, in RC5 (Recommended)". The option said: 992 B gained in the stable version too, as a separate commit; he accepts the ADR later, otherwise it is taken out. This replaces the last sentence of the note above. #5 is new and holds this choice.

From otgw-heap, 2026-12-27, 09:58: ADR-425 (Proposed, not accepted) covers criterion 5, the connection measurement on the heap, and the table of the REST requests. It adds one exception to ADR-053. The number was given out by The Boss at 09:57.

The new tests fail on the old code: 5 failed, 25 passed on a47ade5c0 (test_tcp_ring_diag, test_heaphold_hook, test_rest_gate_diag). The code for beta.1021 is not committed yet. The saving of 4,804 B is computed, not measured.

Robert, typed in the coordinator session, 2026-12-27, 10:21: "Voer alleen memoryverbeteringen uit door heap die echt aangetoond zijn dat ze winst opleveren." The last criterion holds this. Point to settle: the description says that g_restRows, the heap-hold table and g_tcpRing exist in prerelease builds only, so those parts give no gain in the stable release; only the connect trace tables (#5) do.

otgw-heap, 2026-12-27: AC1: mut3755.txt: with all safeguards 11 + 5 tests pass; each of the 7 safeguards removed in turn makes a test fail.

otgw-heap, 2026-12-27: AC3: build of beta.1020 (13d671201) against beta.1021 (64ade68fd): static internal RAM 204352 -> 199544 B (-4808 B), start of the free memory also 4808 B lower, .ino.bin 2370640 -> 2370352 B. The baseline was lowered in the same commit.

otgw-heap, 2026-12-27: AC4: evaluate.py --quick 115 passed, 0 failed; 15 affected test files, 121 passed (tests1021.txt).

Read back by otgw-docs, 2026-12-27: the static memory and the start of the free memory of the images of beta.1020 and beta.1021 give the same figures (4808 B). The mutation and test logs were read, not run again; evaluate.py was not run again. #2 stays open: the output was not compared on a unit. Evidence: OTGW-field-data/_evidence/ram-20261227.

otgw-heap, 2026-12-27, for #6: beta.1020 -> beta.1021: -4808 B (test builds only). beta.1023 -> beta.1025, the connect trace tables: 182744 -> 181760 B (-984 B), the free memory starts 984 B lower, .ino.bin +96 B; also in a stable build. Both measured on builds with the same other sources. The number on a unit follows for information; when 984 B stays within the noise there, that is reported as such.

Read back by otgw-docs, 2026-12-27: check_static_ram.py on the images gives the same figures for both commits (4808 B and 984 B), and the free memory starts at 0x3fcb0eb8 in beta.1023 and at 0x3fcb0ae0 in beta.1025.

Robert, interactive in the coordinator session, 2026-12-27, 11:22: "Accepteren (Recommended)", to the question whether he accepts ADR-425. The question named both parts: the tables of the connection measurement, and the table of the REST requests in test builds. The option said that it comes in RC5 as beta.1033, and that he is told when the measurement on a unit shows nothing. The status in the ADR itself is set on the RC5 lane, because the file is not on dev yet.

Criterion 5, 2026-12-27. Output: on an Original OTGW with an ESP32-S3 module (PSRAM), beta.1039+2b300d1 gives the same four line formats, with the same fields, as beta.883, beta.999 (0cbe961) and beta.999 (e3f3b88) on the same board; compared by otgw-heap and again by otgw-docs with the numbers masked. On beta.1039: "connect-trace end entries=8 samples=32 restarts=2 traceMin=72652 phaseMin=72652 match=1" and "connect-probe end kept=19 calls=339". Memory: read in the code (MQTTstuff.ino), taken in connTraceBegin() and connProbeReset() and given back in connTraceEnd() and connProbePrint(); static memory 984 B lower. Not tried: a start of the measurement when the memory for the tables cannot be had; from the code it then keeps no records and prints only the end line. Separate commit 3bee3acb9; ADR-425 accepted by Robert, interactive 11:22 on 2026-12-27: "Accepteren (Recommended)". Evidence: OTGW-field-data/bench-63/1039, 3745 and 3516ac9.

Criterion 2 stays open. Seen on the same board on 2026-12-27: the first answer of debug/restgate has no rows, the second one has. The comparison with the build before it still has to run on an OTGW32.

2026-12-27, free internal memory at rest on an OTGW32 without PSRAM, nothing connected, beta.1021 against beta.1020, three starts per build in turns, median of 5 minutes per start: 125048 to 129864 B, so 4816 B more (4808 B computed from the builds). Largest spread between starts of one build in the series 28 B. No unasked restart, crash log empty. Measured on the measuring builds, not on the commits as they stand on the new base. Evidence: OTGW-field-data/bench-unit2/ram/rest (results.json, run.out) and the ledger, 16:07.

Criterion 2 stays open. Compared on the same OTGW32, beta.1020 and beta.1021: in debug/restgate exactly rmax_n1_p95, dur_p99_ms and life_p99_ms are gone from the rows, and the other fields stand in the same order. Two points are left. The first answer of debug/restgate has no rows, because that request makes the table; that is not the same output as before. And the heap hold (telnet keys H and K) was not compared on a unit; a host test and reading the code cover it.
<!-- SECTION:NOTES:END -->
