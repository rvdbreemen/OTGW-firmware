---
id: TASK-3690
title: Create the webhook and weather task only when one of the two is switched on
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T02:05:02Z'
updated_date: '2026-12-23T06:44:41Z'
labels:
  - firmware
  - heap
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3676000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The webhook task (8192 B stack plus its queue, 9486 B payload, about 10 kB with overhead, calculated) also runs the SAT weather fetch. It exists on every board, also when both features are off, which is the default. Create it at boot when the webhook or the weather is enabled. When one is enabled later, create it once from the loop task, retry when it fails, and show that a restart is needed; never delete it (TASK-1669). webhook.ino is in use by TASK-3617: start after that one has landed. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real functions: no task when both are off; created at boot when one is on; created once when one is switched on later; mutants go red
- [ ] #2 POST /api/v2/webhook/test never creates the task itself and answers with an error when there is no task, instead of 200
- [ ] #3 A failed creation is retried and visible to the user
- [ ] #4 Bench OTGW32 with both off: median idle free internal heap at least 9000 B higher, 3 boots per arm
- [ ] #5 Bench Classic: weather switched on while the largest block is under 8192 B gives a fetch or a visible error
- [ ] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 variant B, chosen by the coordinator (14:11): a board with PSRAM makes the task at boot as before. A board without PSRAM makes it at boot or later, only when the webhook or the weather is on. Reason: on .63 with BLE on the median largest block was 7924 B (706+b190fb2, 3 boots), under the 8192 B stack, so a late start there would normally fail until a restart. The shortage is on boards without PSRAM.

Later option A, not built: the stack in PSRAM through platformTaskCreatePinnedPsramStack(). It needs an ADR that amends ADR-263 (its Must Not limits PSRAM buffers to BLE and remote telemetry). Reading the code found no flash access in this task.

Also in this change: a webhook change during a failed start is delivered once the task runs; the webhook and the weather no longer use up each other's try; device/info webhook_task_failed; wh_stack_free in the telnet heap line, to decide about a smaller stack. The text in the web UI waits for Robert. State: written, not compiled, no test run, no build, no bench.

2026-12-22 otgw-webui, web message on lane/task-3690-ui (beta.738, on e9df4ee56): banner while device/info webhook_task_failed is true, five languages, no extra request. webhook-task-failed-3690 11/11 green. Limit: the page does not poll device/info, so the banner can appear late or stay until a reload; the text tells the user to reload. Not run: a real board, the rest of the web sweep.

2026-12-22: the first build of the candidate 03c9cb576 failed: OTGW-firmware.h still declared testWebhook() as void while webhook.ino returns bool since 8382571d0. Fixed in beta.745 (local). New host test test_the_header_declares_what_webhook_ino_defines: 1 failure on the old line (testWebhook), 10 tests OK on the fix. evaluate.py and the host tests did not see it, because none of them compiles the whole firmware.

Gate area (2026-12-22): tests/test_webhook_task_when_used.py belonged to no gate area, so tests/test_gate.py was red (15 tests, 1 failure, on 2960171a8). The family webhook is now in FULL_ONLY_FAMILIES of scripts/gate.py; 15 of 15 green.

2026-12-23: public in 2.0.0-beta.750, 2026-12-23 07:03. No acceptance criterion ticked from this.
<!-- SECTION:NOTES:END -->
