---
id: TASK-3226
title: >-
  REST on async_tcp: admission and unguarded make_shared (restSendChunked,
  telemetry download Dl) abort on std::bad_alloc below the 8 KB block guards
status: To Do
assignee: []
created_date: '2026-12-03T17:32:00Z'
updated_date: '2026-12-22T11:59:32Z'
labels:
  - firmware
  - heap
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1229000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3122 AC3 (inventory in its notes, 2026-12-03). REST handlers run on async_tcp (restAPI.ino:44-45), where no catch sits above an operator new, so a std::bad_alloc aborts (field case TASK-2910, .61 beta.388, restAPI.ino:220-223). TASK-2910 made only sendApiBusy abort the connection below REST_BUSY_MIN_MAXBLOCK (4096, restAPI.ino:226). The processAPI admission (restAPI.ino:2832-2845) checks connection cap and in-flight cap but not the heap. Two allocation sites run unguarded on async_tcp: jsonChunked.h:117 (make_shared<RestEmitFn> in restSendChunked, 3 callers in restAPI.ino) and restAPI.ino:3917 (make_shared<Dl> in sendRemoteTelemetryDownload; downloading.exchange(true) at :3908 is set before the allocation). INFER: the library may already fail earlier (new AsyncWebServerRequest) at that heap level; the gain exists only in the window between 4096 B and the largest handler allocation, not measured. First step of the task is to measure that window; close as 'not needed' if it is empty.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host or bench measurement states the heap window (largest free block) in which processAPI admits a request but the first unguarded allocation on async_tcp fails; the result is written in the task notes
- [ ] #2 If the window is not empty: processAPI refuses or aborts the request below a named block threshold before any allocation, and the Dl download slot is released when its allocation fails; a host test calls the real admission and is red on the code before the change, green after, and a mutant without the guard fails it
- [ ] #3 If the window is empty: the task is closed with the measurement as evidence and no code change
- [ ] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
