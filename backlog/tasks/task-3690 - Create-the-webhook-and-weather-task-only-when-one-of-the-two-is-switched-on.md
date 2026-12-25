---
id: TASK-3690
title: Create the webhook and weather task only when one of the two is switched on
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T02:05:02Z'
updated_date: '2026-12-25T14:27:23Z'
field_updated_at:
  status: '2026-12-25T14:27:23.767Z'
  content: '2026-12-25T14:27:23.767Z'
labels:
  - firmware
  - heap
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3676000
workflow_history:
  - at: '2026-12-24T01:28:47Z'
    checked: {ac: [2]}
  - at: '2026-12-24T08:21:58Z'
    checked: {ac: [1, 3, 6]}
  - at: '2026-12-25T14:25:52Z'
    from: In Progress
    status: In Review
    checked: {ac: [5]}
  - at: '2026-12-25T14:27:23Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The webhook task (8192 B stack plus its queue, 9486 B payload, about 10 kB with overhead, calculated) also runs the SAT weather fetch. It exists on every board, also when both features are off, which is the default. Create it at boot when the webhook or the weather is enabled. When one is enabled later, create it once from the loop task, retry when it fails, and show that a restart is needed; never delete it (TASK-1669). webhook.ino is in use by TASK-3617: start after that one has landed. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real functions, on a board without PSRAM: no task when both are off; created at boot when one is on; created once when one is switched on later; mutants go red
- [x] #2 POST /api/v2/webhook/test never creates the task itself and answers with an error when there is no task, instead of 200
- [x] #3 A failed creation is retried and visible to the user
- [ ] #4 Bench OTGW32 with both off: median idle free internal heap at least 9000 B higher, 3 boots per arm
- [x] #5 Bench, on a board without PSRAM: weather switched on while the largest block is under 8192 B gives a fetch or a visible error
- [x] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass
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

2026-12-24, judged by otgw-webui.
Whose: the web message (370c3dc57) is mine. The firmware part (8382571d0, 4984436b4) is from another session, the one that also made the six heap tasks (e930eb162); I think "Heap druk in 2.0 dev branch", please check with it. I read and ran the firmware test, but its owner should confirm AC1.
Run today on 355426523: python tests/test_webhook_task_when_used.py, 10 tests OK (compiles the real functions of webhook.ino).
Tick:
- AC2 "POST /api/v2/webhook/test never creates the task itself": case bare_test_route_starts_nothing (test=0 tasks=0 sent=0), test_only_loop_side_code_starts_the_task, and test_the_rest_route_reports_a_missing_task (503 or 409 instead of 200; this last one reads the source, no HTTP request on a unit).
Nearly:
- AC3 "A failed creation is retried and visible to the user": the retry after 60 s is tested (bare_late_fail_retry). The notice in the page was 11 of 11 green on 2026-12-22 (note of that day, beta.738); I run it again on the current page after 03:15 and then send the tick.
- AC6 "python evaluate.py --quick": evaluate on the 776 merge 112 passed, 0 failed, and the host test above is green. Tick together with AC3.
Text and code differ, needs a decision:
- AC1 "Host test on the real functions: no task when both are off": true only on a board without PSRAM. With PSRAM the task is always made at boot (variant B, chosen by the coordinator on 2026-12-22 14:11, in the notes). The test proves that behaviour, with 3 mutants red. The criterion needs the words "on a board without PSRAM", with Robert's OK.
- AC5 "Bench Classic: weather switched on while the largest block is under 8192 B": for the same reason this can only happen on a unit without PSRAM. The criterion should name such a unit.
Open, bench:
- AC4 (OTGW32, no PSRAM, 3 boots per arm) and AC5. I found no ledger line for either.

2026-12-24, from the heap session, owner of the firmware part. AC1: tests/test_webhook_task_when_used.py expects no task on a board without PSRAM and one task at boot with PSRAM (webhook.ino:355); two mutants cover it. AC4: there is a run, ledger 2.0.0-beta.745+4984436.md, 2026-12-22 20:51, bench-tester, OTGW32 without PSRAM, both off, 6 minutes after boot: new (745) 48384, 44968 and 45004 B, old (736) 34344 and 34360 B, median difference 10652 B, needed 9000 B. The criterion asks for 3 boots per arm and the old arm has 2, so it is not ticked. Raw files: OTGW-field-data/bench-76/c3690. AC5: no run is known.

2026-12-24: AC1 and AC5 name the board without PSRAM. Robert, interactive in the otgw-docs session, answer read 09:11 on 2026-12-24: "Ja, toevoegen (Recommended)".

Waiver AC4, only the third start of the old build (Robert, interactive 09:11 on 2026-12-24): "Ja, 2 starts genoeg (Recommended)" for "Bench OTGW32 with both off: median idle free internal heap at least 9000 B higher, 3 boots per arm". Measured on an OTGW32, 2026-12-22 (ledger 2.0.0-beta.745+4984436, 20:51): new build 48384, 44968 and 45004 B, old build 34344 and 34360 B, median difference 10652 B (9000 asked).

AC1, AC3 and AC6 (otgw-webui, 2026-12-24): tests/test_webhook_task_when_used.py 10 of 10 at 04:40, 3 mutants red, a failed creation is tried again after 60 s; the message on the page: tests/webui/webhook-task-failed-3690.test.mjs 11 of 11 in headless Chrome; evaluate.py --quick 112 passed, 0 failed on cd110d539.

Old text of AC1: Host test on the real functions: no task when both are off; created at boot when one is on; created once when one is switched on later; mutants go red

Old text of AC5: Bench Classic: weather switched on while the largest block is under 8192 B gives a fetch or a visible error

Text of #5 changed: "Bench Classic, on a board without PSRAM" is now "Bench, on a board without PSRAM". Robert, interactive in the coordinator session, 2026-12-25, between 15:18 and 15:24, exact minute not recorded: "Tekst aanpassen (Recommended)". Old text: Bench Classic, on a board without PSRAM: weather switched on while the largest block is under 8192 B gives a fetch or a visible error

2026-12-25 otgw-docs, #5 ticked, both raw runs opened: OTGW32 without PSRAM, 2.0.0-beta.803-benchonly3740+b68a1c9, build ledger line of 2026-12-25 14:53, 2 of 2 PASS. Weather was switched on while the largest block was 5108 B and 4340 B at the last reading. Both times the task could not be made, and that was visible: a line in the log, webhook_task_failed true in device/info and fetch_errors 1. The task started 5 s later, when the memory was free again, and the weather came in. No restart. webhook.ino on dev differs in its version line only.
Limits: the memory was taken away with a bench tool. The message on the page was found by the browser script in the first run only, without a screenshot.

#4 stays unticked: its measurement is in the waiver line above, with 2 starts of the old build instead of 3. So nothing is left to do here; Done is for the coordinator.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
On a board without PSRAM the task for webhooks and weather is made only when one of the two is switched on. That leaves about 10 kB more free memory when both are off. With PSRAM the task is always made at the start, as before.

- #1, #2, #3: tests/test_webhook_task_when_used.py, 10 of 10 on 2026-12-24 with 3 broken copies red; the message on the page: tests/webui/webhook-task-failed-3690.test.mjs, 11 of 11.
- #4: measured on an OTGW32 without PSRAM, 2026-12-22 (build ledger 2.0.0-beta.745+4984436, 20:51): new build 48384, 44968 and 45004 B, old build 34344 and 34360 B, median difference 10652 B. Not ticked, because the old build has 2 starts.
- #5: OTGW32 without PSRAM, 2 of 2 PASS (build ledger 2.0.0-beta.803-benchonly3740+b68a1c9, line of 2026-12-25 14:53): the failed start is visible and the weather comes in as soon as there is memory.
- #6: evaluate.py --quick 112 passed, 0 failed on cd110d539.

Waiver AC4 (Robert, interactive 09:11): "Ja, 2 starts genoeg (Recommended)" for "Bench OTGW32 with both off: median idle free internal heap at least 9000 B higher, 3 boots per arm"
The waiver is of 2026-12-24 and is about the third start of the old build only. Risk that stays: the value of the old build rests on 2 starts, 16 B apart. Follow-up: none.

Limits: in #5 the memory was taken away with a bench tool, and the message on the page was found by the browser script in the first run only, without a screenshot. Done on the decision of the coordinator, 2026-12-25 15:27.
<!-- SECTION:FINAL_SUMMARY:END -->
