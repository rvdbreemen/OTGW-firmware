---
id: TASK-3506
title: >-
  OTGW32 .76 (no PSRAM, beta.643): health reports rest_max_inflight 4 but bursts
  with 4 in flight get 503 on about half the requests; what does the admission
  rule count versus what health reports
status: To Do
assignee: []
created_date: '2026-12-17T14:20:28Z'
updated_date: '2026-12-22T12:06:30Z'
labels:
  - bench
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1411000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Facts only, no cause and no fix proposed. Source of the measurements: the bench-tester's final .76 report (beta.643, board without PSRAM, free heap 25 to 30 kB), relayed by the coordinator; the raw files were not opened by the architect. MEASURED: health reports rest_max_inflight 4 right before each burst; over the run the bursts with 4 in flight gave 44 x HTTP 503, 42 x 200 and 10 errors (reset or timeout, only around the hang at 15:04:53); burst B1 at 15:12: 7 x 200 and 5 x 503, burst B2 at 15:16: 5 x 200 and 7 x 503 (12 GETs each); the control with 1 in flight: 6 x 200 and 0 errors; hd_rest_503 was 0 after the flash and 50 at the end, and grew only after the 4 in flight bursts. The same 6 of 12 503s were seen on the first burst on beta.641 on this unit earlier (bench-tester's report of 14:27, first burst after boot). CODE (opened at origin/dev, file:line): rest_max_inflight in health is restAdvertisedInflight() (restAPI.ino:4062, function restAPI.ino:130-144): the base cap (4) when restRuleVerdict(maxBlock, freeHeap, rmax) is RGR_NONE at the moment of the health request, otherwise 1. The rule (restGateDiag.h:24-26 and :33-36): largest block at least 8192 and free heap at least 8192 + REST_RMAX 14336 = 22528. Admission of a request (restEffectiveInflightCap, restAPI.ino:111-122): with nothing in flight one request is always admitted; otherwise the same verdict is taken at that moment, the cap is the base cap when it holds and the number already in flight (nothing new) when it does not; a refused request gets the 503 and counts in a per-reason counter (restGateCountRefusal, restAPI.ino:2240-2250). So the same rule is evaluated at two moments: for health at a quiet moment, for admission while other requests run. A request in flight lowers the free heap (REST_RMAX is the measured transient dip of one request, 14336 B, restAPI.ino:100-101). WEB UI RULE: the web UI keeps at most rest_max_inflight requests in flight (CLAUDE.md rule, ADR-325), so a browser could meet the same 503s on an OTGW32. OWN LINE, not established: a hang from 15:04:52 to about 15:07:50 (self recovered, WiFi drop NOT_AUTHED for about 2 s at about 15:07:50, no reboot, no crash log), not reproduced in 3 more bursts; cause unknown. NOT KNOWN: which of the per-reason counters (block, free, cap) the 44 refusals fell on (/api/v2/debug/restgate shows them); the free heap and largest block at each refusal; whether the 4 in flight bursts are what a browser sends.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The per-reason refusal counters (block, free, cap) and the free heap and largest block at the moment of the refusals are read from /api/v2/debug/restgate on .76 after a 4 in flight burst, with the numbers in the notes
- [ ] #2 Notes state, with file:line and the measured numbers, what the admission rule counts at the moment a second request arrives versus what restAdvertisedInflight() reported at the health request; CODE and MEASURED labelled, no fix proposed
- [ ] #3 Notes state whether a browser following rest_max_inflight meets the same 503s on this unit (a run with the real web UI, or a burst shaped like its page load), with the result
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Read only first: bench-tester reads /api/v2/debug/restgate and health before and after one 4 in flight burst on .76; architect reads the rule against the numbers and writes the facts in the notes; the hang gets its own follow-up only if it repeats; any change to ADR-300 or ADR-325 is a separate decision for Robert.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Option from TASK-3515 (2026-12-17, otgw-architect, no code, not decided): to settle whether health.rest_max_inflight and the admission refusals agree, add a prerelease-only per-request diagnostic that logs, in the same call that answers /api/v2/health (and at each admission refusal), the in-flight count, platformMaxFreeBlock() and platformFreeHeap() and the verdict of restRuleVerdict, one line per request, so a bench run can pair the three numbers instead of two requests apart. Reason: on beta.642 the bench-tester could close 7 of 11 odd rows from his 5 s polls; 4 rows (health said 4 with a block of 3572, 7924 or 7668 half a second away, one with health.heap 22320) stay open because the block changes from 3572 to tens of thousands within 0.5 s under 4 pollers. The existing restgate seq lines (restAPI.ino:2288) were not in that telnet capture. Whether it belongs in TASK-3506 or a small sibling task is the owner's call.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
