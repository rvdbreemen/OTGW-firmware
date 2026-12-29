---
id: TASK-3470
title: >-
  GitHub-route update 629 to 635 on a PSRAM unit stops at settle with the web
  files not installed: device/info stays 503 (REST admission, maxblock under
  8192) after the restart
status: To Do
assignee: []
created_date: '2026-12-16T14:55:22Z'
updated_date: '2026-12-29T23:26:15Z'
field_updated_at:
  content: '2026-12-29T23:26:15.588Z'
labels:
  - firmware
  - update
  - bench-finding
milestone: 2.1.0
dependencies: []
priority: high
ordinal: 1380000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench finding: the built-in update from the GitHub source, beta.629 to beta.635, on bench unit .63 (OTGW Classic S3 with PSRAM) ends at the settle step with the app on 635 and the web files still 629 (a half-done update), because device/info keeps answering 503 after the restart. Facts from the bench-tester, 2026-12-16; n=1; cause of the low maxblock unknown. Related: TASK-3469 (tester tjfs, a different message).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Reproduced a second time on .63 on the old code (only the bench-tester flashes), or a stated reason it does not reproduce
- [ ] #2 Explained from counters or a log taken during the run: what holds the largest free block below 8192 after a restart on this unit
- [ ] #3 A decision and a fix with red-then-green: settle does not need device/info when the REST admission rule starves it, or the update path is exempt from the admission rule
- [ ] #4 A repair path for a half-done update (new app, old web files) is documented, with the relation to the web files repair of ADR-341
- [ ] #5 Find which code path answers device/info with 503 without a BUSY log line, and name it with file and line
- [ ] #6 The update page settle step does not end in a half-done update when device/info is stuck: it falls back to health and version.hash, or continues with the web files step
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Facts (bench-tester, .63 = OTGW Classic S3 with PSRAM, 2026-12-16, click at 1550:20 on his clock): handover ok, updater answered, firmware sent, new firmware ran. From the first poll the page shows 'Waiting for the unit to answer: it is busy (HTTP 503...)', stops after 60 s with 'Stopped at: settle' and says do not reload.

Unit log (bench-tester): REST BUSY 503 at boot+3 s (maxblock=6132, need>=8192; freeheap=21068, need>=22528); later maxblock 7156, freeheap 23976. /api/v2/health 200 and /api/v2/settings 200; device/info still 503 3 minutes later; version.hash still the 629 githash: app 635 with 629 web files.

Contrast and scope (bench-tester): the same route on .76 (no PSRAM) worked in 97 s. This is not the tjfs message (his: 'The updater did not answer at this address within a minute', TASK-3469). n=1. Links: ADR-300 (REST admission by measured need), ADR-321 (one-click upgrade), ADR-341 (web files repair). No cause claim in this task. Created by the architect on the coordinator's order, plan only. Agent: Claude (otgw-architect), 2026-12-16.

Stuck-state evidence (bench-tester, .63, 2026-12-16): /api/v2/health answered 200 in all 9 probes (UP, heap 23884 to 26240, rest_max_inflight 1); /api/v2/device/info answered 503 in all 9 probes and did not recover within 9 minutes after the restart. REST BUSY lines in the capture appear only at boot+4 s, +64 s and +70 s (maxblock 6132, 7156, 7156); the 9 later 503s left NO BUSY line. So the 503 may not come only from the admission rule: not established, to be read in code (which handlers answer 503 and with what log).

Recovery (bench-tester): an fs-only OTA from the public 635 assets took 22 s, and device/info answered 200 30 s later. The bootcount read 1 after the fs write (it was 20 before); the cause is not established, an fs write resetting it is unverified.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". The new milestone is no waiver of criterion 3 of TASK-1740 (open bugs with a high priority).

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
