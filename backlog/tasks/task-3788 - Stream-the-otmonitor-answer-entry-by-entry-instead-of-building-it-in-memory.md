---
id: TASK-3788
title: Stream the otmonitor answer entry by entry instead of building it in memory
status: Done
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-23T23:50:27Z'
updated_date: '2026-12-31T00:02:09Z'
field_updated_at:
  status: '2026-12-31T00:02:09.118Z'
  content: '2026-12-31T00:02:09.118Z'
labels:
  - firmware
  - web-ui
  - heap
milestone: 2.0.0
dependencies:
  - TASK-3710
priority: high
ordinal: 3744000
workflow_history:
  - at: '2026-12-23T23:50:33Z'
    status: To Do
  - at: '2026-12-23T23:51:13Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T18:36:52Z'
    checked: {ac: [5]}
  - at: '2026-12-25T13:29:21Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 6]}
  - at: '2026-12-31T00:02:09Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-23 21:58 (relayed by the coordinator): "Web answers that do not fit in memory: Have you considered to stream the data, instead of building the anwser in memory before sending it? That's the strategy that we ended up using in the 1.x firmware a lot, to save memory. No buffers, but stream the data." And 22:01: "Ga in elk geval streamen bij otmonitor, want schijnbaar gaat het daar goed fout."

GET /api/v2/otgw/otmonitor (and its alias telegraf) builds the whole answer in a buffer that starts at 2048 B. The page asks for it every 2 s. For 2.0.0, after TASK-3710. It is not shown that otmonitor causes the drop in free memory during a page load: that question stays with AC1 of TASK-3710.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The answer is sent entry by entry; no buffer holds the whole answer, and no static RAM is added
- [x] #2 Readers get the same JSON: same keys, order and types, with 0 and with 16 Dallas sensors, S0 on and off; an entry never comes from a second pass over the answer
- [x] #3 The state lock is taken per window with the bounded wait and never held between two windows
- [x] #4 When memory runs out halfway the answer does not look complete to the browser, shown by a test
- [x] #5 On .76 the lowest free heap with the page open is measured on the old and the new build, with the limits written down before the first run
- [x] #6 A host test on the real function is red on the old code for the memory peak and green on the new; the JSON is valid at every window size from the longest entry up, also with values and the Dallas list changing halfway; a smaller window ends in a broken connection, never in a loop or an answer that looks complete
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Entries with fixed numbers (38 values, 16 Dallas places, the tail), each written whole into the piece the web library asks for; only the next entry number is kept, inside the answer object. An entry that does not fit goes to the next piece; one that does not fit an empty piece breaks the connection. Lock per piece. Steps: test on the real function and the real library sending code, red on the old code; then the code; build with check_static_ram.py after TASK-3710; bench on .76 with limits written down first. Full plan: OTGW-field-data/_comms/plan-otmonitor-stream_2026-12-23.md. Simpler form without a carry buffer agreed by the coordinator, 2026-12-23.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24 otgw-architect: this task was TASK-3783 on lane/dev2-docs (c4dab65ec). That number was already used on dev, so it moved here with the same text.

2026-12-24 otgw-dev-2: the change is 8d40b5f78 (2.0.0-beta.843) on lane/task-3788-rc3, on top of 0a6d7da9c, with the page test eed3a7be2. Not pushed, not built. Host test tests/test_rest_otmonitor_stream.py on the real handler and the real sending code of the library: 8 of 8 green with the change, 5 of 8 red on the old source. Most memory for one answer: 5456 B before and 3424 B after without Dallas sensors, 11539 B and 3424 B with 16 sensors. Logs: OTGW-field-data/_evidence/task-3788/.

Effect on the REST slots, found by otgw-architect in the second read: when memory runs out halfway and is not back within about half a second, the answer is lost after about 5.5 s, and it holds one of the two REST slots during that time. Monitor > Values does not refresh meanwhile. The old answer kept trying once it was queued. The host test shows it: of the answers that hit a short lack of memory 4 recovered and 12 gave up, longest wait 5505 ms. Such an answer counts in hd_weback_abort and no longer in hd_web_cut. The other answers in pieces already behave like this, so it does not stop RC3.

A test limit that was wrong and is repaired: the test asked for more than 10 cases in which the answer changed halfway. The largest window grew by only 73 B per case, and only about one case in four was longer than one piece of 2864 B, so 40 cases could not reach that. The limit stayed, the number of cases went from 40 to 120.

Evidence: the logs above, OTGW-field-data/_comms/second-read-843-3788_2026-12-24.md and OTGW-field-data/_comms/bench-request-843-3788.md.

Static RAM for AC1, compared by otgw-dev-2 on 2026-12-24: build 2.0.0-beta.855+3ede088 (holds this change) uses 122932 B, trial build 2.0.0-beta.840+0a6d7da (does not) 122940 B, both from "RAM:" in the build log. Compared name by name with nm: the RAM variables that differ belong to the Ethernet and WiFi changes in the same build. This change adds none. It adds two tables of 32 B each (vtable for RestEntryWindow and RestEntryComma), and those are in flash.

2026-12-24, otgw-bench-tester, AC5 is met on .76, limits written before the first run.
Old build 2.0.0-beta.840+0a6d7da, new build 2.0.0-beta.855+3ede088, 3 starts each; limits in _comms/bench-limits-3788.md, fixed before the first run.
- Part A, memory per otmonitor request (median per start, 25 of 25 samples): 7792, 7796, 7792 B old; 5360, 5352, 5356 B new. At least 2432 B less, limit 1000 B: confirmed.
- Part B, page open 2 minutes, hd_min_free_heap before/after: 88852/77536, 78436/78436, 84572/82604 B old; 77108/77020, 85956/70820, 87880/80832 B new. No FAIL. Only a big loss would show.
- Limit of this result: it is the gain of the whole build 855. It also holds TASK-3688, 3691, 3485 and 3819; beta.843 alone was not measured.
Ledgers of 2.0.0-beta.840+0a6d7da (14:43) and 2.0.0-beta.855+3ede088 (16:59 and 17:00).

2026-12-25 otgw-docs, evidence opened and read back. Evidence: OTGW-field-data/_evidence/task-3788/red.log (5 of 8 red on the old source) and green.log (8 of 8), again 8 of 8 in the full test run on 240132f1c, the code of 2.0.0-beta.883 (OTGW-field-data/_evidence/cand-883/result.txt). The change is on dev.
#1: test_memory_peak (most 3472 B, so no buffer with the whole answer fits in it). Static RAM: 122932 B with and 122940 B without the change, compared by name with nm (note above).
#2: test_same_answer compares keys, order and types with 0, 1 and 16 sensors and S0 on and off; test_values_that_change_halfway finds no key twice.
#3: test_lock_per_piece: 100 ms bounded wait, and the lock is not held after a piece.
#4: test_no_memory (no broken answer that looks complete) and tests/webui/otmonitor-broken-off-3788.test.mjs, 4 of 4.
#6: test_memory_peak is red on the old code; test_every_piece_size, test_filler_never_ends_early_or_loops and test_values_that_change_halfway, in which S0 and the list of sensors change too.
All criteria are ticked. To In Review: whether the bench result of #5 is enough for Done is for the coordinator.

2026-12-31 00:56, Claude-dev-2: all criteria are ticked and the bench of #5 is done. In Review only because the note of 2026-12-25 leaves it to the coordinator whether that bench result, of the whole build 855, is enough. Proposal: Done.

2026-12-31 01:01: Done on the word of OMP-Coordinator (2026-12-31 01:01): the criteria are ticked and the bench result exists, so the earlier reason to wait is gone.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The otmonitor answer goes out entry by entry instead of from one buffer that holds all of it. In v2.0.2, first public in 2.0.0-beta.855.

#1, #2, #3, #4, #6: tests/test_rest_otmonitor_stream.py, 5 of 8 red on the old code and 8 of 8 green now (OTGW-field-data/_evidence/task-3788/red.log and green.log); tests/webui/otmonitor-broken-off-3788, 4 of 4. No static RAM is added.
#5: bench on an OTGW32, limits written before the first run: at least 2432 B less memory per request (limit 1000 B) in 3 of 3 starts; no big loss with the page open. Ledgers of beta.840+0a6d7da and beta.855+3ede088.

Limit: #5 is the gain of the whole build 855, which also holds TASK-3688, 3691, 3485 and 3819. This change alone was not measured.
<!-- SECTION:FINAL_SUMMARY:END -->
