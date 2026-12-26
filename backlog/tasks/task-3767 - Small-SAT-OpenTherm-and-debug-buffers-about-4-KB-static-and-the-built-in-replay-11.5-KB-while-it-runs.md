---
id: TASK-3767
title: >-
  Small SAT, OpenTherm and debug buffers, about 4 KB static, and the built-in
  replay 11.5 KB while it runs
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-23T15:15:24Z'
updated_date: '2026-12-26T17:37:59Z'
field_updated_at:
  status: '2026-12-26T14:37:10.175Z'
  assignee: '2026-12-26T14:37:10.175Z'
  content: '2026-12-26T17:37:59.637Z'
labels:
  - heap
  - debug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3726000
workflow_history:
  - at: '2026-12-23T15:18:27Z'
    status: To Do
  - at: '2026-12-26T14:37:10Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T16:29:09Z'
    checked: {ac: [3, 4, 6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Fourteen small items: working buffers of the other board type (1088 B), settings parse buffers (521 B), the replay line (512 B), a second log copy (512 B), telnet receive buffers (500 B), the simulation command trace (sat-12 and diagnostics-10 are the same ring, 224 or 336 B), pressure ring (242 B), message buffers (232 B), forecast (192 B), two per-message tables (134 B), Dallas records (128 B) and the unread off-time sum of the hourly buckets (96 B; the cycle history of sat-7 went with TASK-3741). SAT control does not change. ADR-053 and ADR-247 apply. Each part is its own commit. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings sat-7 (rest), sat-10, sat-11, sat-12, ot-pic-4, ot-pic-6, ot-pic-7, diagnostics-7, diagnostics-8, diagnostics-10, gap-3, gap-7, gap-8, gap-9. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every part has a host test that gives the same result before and after
- [ ] #2 Robert has decided about the shorter simulation command trace, which changes an array in the SAT status answer, before that part starts
- [x] #3 ADR text that a part needs is accepted by Robert before that part is pushed
- [x] #4 The built-in replay gives the same bytes as tests/fixtures/otgw_simulation.builtin.log
- [ ] #5 scripts/check_static_ram.py before and after shows the saving, and the baseline is lowered in the same change
- [x] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

2026-12-26, beta.998, one commit (number block decided by the coordinator, 15:27). Parts and calculated static RAM: daily off-time sum nobody reads 96 B; Dallas record 24 to 16 bytes 128 B; three SAT message buffers to locals 232 B; line buffer of both telnet objects 128 to 4 bytes 248 B; second copy of a log line 512 B; replay line buffer 512 B, back in use while a replay runs (ADR-421). Total 1728 B. The build gives the measured value.

Who uses what: the log line buffer has one writer, the loop task; every caller has printed the text to telnet before the send and clears the buffer after it, so the UTF-8 repair happens in that buffer. The replay line buffer is used by the loop task only and is freed in the branch that ends the replay, not in otgwFixtureFree(), because that also runs when an uploaded recording is opened again. A failed allocation turns the replay off, so the PIC task does not stay parked.

Stack: the three message buffers are 72 to 80 bytes. The path that ends a cycle already calls _flowPercentile() with 1024 bytes on the stack of the same task. The free stack of the loop task is not measured.

Left out of RC3: the shorter simulation command trace (criterion 2, coordinator 15:24, changes an API answer); pressure ring in 16 bits (242 B): the pressure alarm tests feed values finer than two decimals and then go red; settings parse buffers (521 B): updateSetting() can reach writeSettings(), which writes the shared buffer; buffers of the other board type (1088 B); per-message tables (134 B); forecast (192 B); built-in replay without inflating; telnet receive ring (252 B).

Robert, typed in the coordinator session, 2026-12-26 15:18: "Pak 3868,3869,3741 en 3742 plus 3767, 3754 en 3769. 1. Ja, de echte fouten moeten er opgelost worden, dus pak ze. En het geheugen ook. Zorg dan dat ze in RC3 meekomen." So this task goes into RC3 (milestone 2.0.1 becomes 2.0.0). Coordinator, 15:22: the shorter simulation command trace is left out of RC3. Criterion 2 stays open: Robert has not decided about that part.

Evidence 2026-12-26. AC3: ADR-421 was Accepted (Robert's approval in advance) before the push of f4829404c. AC4: test_inflated_bytes_are_the_log_byte_for_byte in tests/test_sim_fixture_builtin.py, 21 tests rc 0 on f4829404c. AC6: 22 affected test files rc 0, evaluate.py --quick rc 0.

Measured per part, ELF of beta.994 against beta.999: wsSafeBuf and its flag 513, replay line buffer 508, telnet 124 + 124, SAT message buffers 152 + 80, DallasrealDevice 128, daily buckets 96; together 1725 B (calculated 1728). Open: AC1, the telnet part has only a test that its line buffer is out of reach, no comparison before and after; AC2, the shorter command trace is not built and waits for Robert; AC5, the baseline is lowered by otgw-dev in a separate commit. A run on a unit is requested in _comms/bench-request-3754-3767-ram.md; it does not block RC3 (The Boss, 16:46).

Bench on .76 (OTGW32, no PSRAM) with 2.0.0-beta.999+e3f3b88, steps 5 to 11, PASS (ledger line 2026-12-26 18:35): a file of 5 lines gives source file and 33 lines in the right order; ten starts each begin with line 1; free heap 114024 B before and 114620 B after the replay; built-in replay after the file was deleted, 26 lines; 572 lines on the log page in 7 minutes, each with time and frame; the telnet keys work the same after a line of 300 characters. No restart, settings equal.

While a replay from a file ran, 5 to 7.5 kB less was free, not the 0.5 kB the bench request expected. The request counted only the line buffer of 512 B. The file stays open during the replay, with a read buffer of 4096 B from the Arduino file layer and about 0.5 kB of LittleFS cache (read in the code, not measured). It stayed open before this task too. The rest, up to about 2.5 kB, is not explained; telnet with debug output was open.
<!-- SECTION:NOTES:END -->
