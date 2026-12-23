---
id: TASK-3788
title: Stream the otmonitor answer entry by entry instead of building it in memory
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-23T23:50:27Z'
updated_date: '2026-12-23T23:51:13Z'
field_updated_at:
  status: '2026-12-23T23:51:13.890Z'
  content: '2026-12-23T23:51:13.891Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-23 21:58 (relayed by the coordinator): "Web answers that do not fit in memory: Have you considered to stream the data, instead of building the anwser in memory before sending it? That's the strategy that we ended up using in the 1.x firmware a lot, to save memory. No buffers, but stream the data." And 22:01: "Ga in elk geval streamen bij otmonitor, want schijnbaar gaat het daar goed fout."

GET /api/v2/otgw/otmonitor (and its alias telegraf) builds the whole answer in a buffer that starts at 2048 B. The page asks for it every 2 s. For 2.0.0, after TASK-3710. It is not shown that otmonitor causes the drop in free memory during a page load: that question stays with AC1 of TASK-3710.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The answer is sent entry by entry; no buffer holds the whole answer, and no static RAM is added
- [ ] #2 Readers get the same JSON: same keys, order and types, with 0 and with 16 Dallas sensors, S0 on and off; an entry never comes from a second pass over the answer
- [ ] #3 The state lock is taken per window with the bounded wait and never held between two windows
- [ ] #4 When memory runs out halfway the answer does not look complete to the browser, shown by a test
- [ ] #5 On .76 the lowest free heap with the page open is measured on the old and the new build, with the limits written down before the first run
- [ ] #6 A host test on the real function is red on the old code for the memory peak and green on the new; the JSON is valid at every window size from the longest entry up, also with values and the Dallas list changing halfway; a smaller window ends in a broken connection, never in a loop or an answer that looks complete
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Entries with fixed numbers (38 values, 16 Dallas places, the tail), each written whole into the piece the web library asks for; only the next entry number is kept, inside the answer object. An entry that does not fit goes to the next piece; one that does not fit an empty piece breaks the connection. Lock per piece. Steps: test on the real function and the real library sending code, red on the old code; then the code; build with check_static_ram.py after TASK-3710; bench on .76 with limits written down first. Full plan: OTGW-field-data/_comms/plan-otmonitor-stream_2026-12-23.md. Simpler form without a carry buffer agreed by the coordinator, 2026-12-23.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24 otgw-architect: this task was TASK-3783 on lane/dev2-docs (c4dab65ec). That number was already used on dev, so it moved here with the same text.
<!-- SECTION:NOTES:END -->
