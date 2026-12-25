---
id: "ADR-395"
title: "A search for Bluetooth sensors starts only with 72,000 B of free memory (amends ADR-365)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-257"
  - "ADR-300"
  - "ADR-365"
topics:
  - "ble"
  - "heap"
aliases:
  - "BLE start limit"
  - "low_memory"
components:
  - "BLE scanner activation gate (SATble)"
symbols:
  - "BLE_LATE_START_MIN_FREE"
  - "satBLELoop"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-395 A search for Bluetooth sensors starts only with 72,000 B of free memory (amends ADR-365)

## Status

Accepted, 2026-12-24.

**Decision Maker:** User: Robert van den Breemen. Robert answered on 2026-12-24, interactive, 12:49, passed on by the coordinator: "Ja, 72.000 na meting (Recommended)". The measurement was done the same day on beta.840: BLE costs 46,060 B, less than the 49,400 B that was set as the limit before the run. So the condition in the answer is met.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-heap)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive 2026-12-24 12:49 in the coordinator session: 'Ja, 72.000 na meting (Recommended)'. The measurement was done the same day: BLE costs 46,060 B on beta.840, under the limit of 49,400 B that was fixed before the run"
    changed_via: adr-kit lifecycle
```

## Context

ADR-365 starts the BLE scanner (Bluetooth Low Energy, for wireless room sensors) only when it is used. A search that the user starts with **Rescan** needs at least 60,000 B of free internal memory. That number was the measured cost of BLE plus about 11 kB. It could not be higher then: the test unit had about 68,400 B free without BLE on beta.706.

Two things are different now.

**The rest is smaller than it looked.** BLE costs 48,448 B (test unit .63, beta.706, on against off, medians of 3 starts each). A start at 60,000 B leaves about 11,550 B. Of that, 7,760 B is RTC (real-time clock) memory, a slow area that the allocator uses last. On beta.835 the difference between all free memory and free memory without that area was exactly 7,760 B in 92 of 92 samples, so nothing used it. About 3,800 B of normal memory is left. One web request can need 14,336 B (`REST_RMAX`, `restGateDiag.h`). So a search could start and then make the web page fail.

**There is more memory.** On beta.835 the same unit had 45,028 B free with BLE on (median of 92 samples in 46 minutes) and 30,588 B at its lowest moment. Without BLE that is about 93,500 B, and 79,000 B at the lowest moment. These two are calculated, not measured.

**Measured afterwards on beta.840, .63, no web page open.** Medians of 3 starts each, about 10 minutes after the start, on and off in turn:

| | Free memory | Free without the RTC area | Largest free block |
| --- | --- | --- | --- |
| BLE on | 46,544 B | 38,784 B | 31,732 B |
| BLE off | 92,604 B | 84,844 B | 47,092 B |
| Cost of BLE | 46,060 B | 46,060 B | 15,360 B |

A search started by the user, one time:

| | Free memory | Largest free block |
| --- | --- | --- |
| Just before | 93,952 B | 51,188 B |
| Just after | 47,412 B | 31,732 B |
| 2 minutes later | 46,516 B | 31,732 B |

The lowest free memory in those 2 minutes was 35,728 B, which is 58,224 B below the value just before the search.

## Decision

A start of the BLE scanner after boot needs at least 72,000 B of free internal memory instead of 60,000 B.

The number is the cost of BLE, 48,448 B, plus 22,528 B, rounded up. The second part is what the firmware asks for before it allows a second web request (`REST_RULE_FNEED_BASE` 8,192 plus `REST_RMAX` 14,336, ADR-300). So after the start there is room for the web page to keep working.

Everything else in ADR-365 stays: when the scanner starts, the new try after 60 s, `scan_state`, and a start at boot for a chosen sensor without this limit.

**What a user notices.** With less than 72,000 B free the page reports low memory after Rescan, and the unit tries again every 60 s.

## Decision Contract

### Must

- Keep the limit in one constant, `BLE_LATE_START_MIN_FREE` in `SATble.ino`.
- Refuse at one byte below the limit and start at exactly the limit.
- Write the free memory and the largest free block in the log line of a refused start.

### Must Not

- Use this limit for the start at boot of a chosen sensor.

### Exceptions

- None.

### Verification

1. **Before this is accepted as final:** BLE on against off on .63 with the new build, 3 starts each. More than 49,400 B means that 72,000 B is too low as well (49,400 plus 22,528 is 71,928), and the number is calculated again.
2. Bench on .63: free memory and largest free block just before and just after a search that starts BLE, and 2 minutes later. The web page keeps working and the unit does not hang.
3. `tests/test_ble_only_when_used.py` runs one byte below the limit and exactly on it.

## Alternatives Considered

### A. Keep 60,000 B

No change. Rejected: about 3,800 B of normal memory would be left, too little for one web request. If this proposal is refused, the release notes should say that a search can make the web page slow or refuse requests until the next restart.

### B. Compare with the free memory without the RTC area

More exact, because BLE cannot count on the slow area. Rejected: the firmware keeps that figure for diagnostics only (`platform_esp32.h`), and all other limits use the total. As long as the slow area stays unused, both ways give the same answer.

### C. Add a limit for the largest free block

BLE also needs some large pieces. Not chosen now: we do not know the largest piece the BLE library asks for, so a number would be a guess. Measurement 2 gives the first figures.

## Consequences

**Benefits**

- About 24,000 to 26,000 B is left after a start at the limit, calculated from the measured cost. At the lowest moment it is about 13,800 B; with 60,000 B that would be about 1,800 B.

**Trade-offs**

- A search is refused more often than with 60,000 B. On the test unit there is about 7,000 B between the limit and the calculated lowest moment with a web page open.
- At the limit, the lowest moment (about 13,800 B) is below what the firmware asks for before a second web request. So a request can be refused for a moment, and the page asks again.

**Risks and mitigations**

- *Risk*: on a busy unit the search never starts. *Mitigation*: it tries every 60 s, the page says why, and a restart gives the most free memory.
- *Risk*: a start hangs because the memory is split in small pieces. This limit looks at the total, as in ADR-365, so the risk is smaller and not gone. *Mitigation*: measurement 2 went well one time, with 51,188 B as the largest block before the start. A start with smaller blocks is not tested.

## Related Decisions

- **ADR-365 (the BLE scanner starts only when it is used)**: amended, only the number in point 3 of its decision.
- **ADR-300 (REST (Representational State Transfer, the web API) requests admitted by measured memory need)**: gives the 22,528 B. Not changed.
- **ADR-257 (no BLE without PSRAM (pseudo-static RAM, extra and slower memory))**: not changed.

## References

- TASK-3691. `src/OTGW-firmware/SATble.ino`: `BLE_LATE_START_MIN_FREE`, `satBLELoop()`.
- Cost of BLE: build ledger `OTGW-field-data/_builds/2.0.0-beta.706+b190fb2.md`.
- Free memory on beta.835: `OTGW-field-data/bench-63/rc2/soak_63_835w.jsonl`, 2026-12-24, 11:58 to 12:43.
- Cost of BLE and the search on beta.840: build ledger `OTGW-field-data/_builds/2.0.0-beta.840+0a6d7da.md`, `bench-63/840/c1.out` and `c2.out`.
- Robert's answer of 12:49: `OTGW-field-data/_comms/robert_dm_answers_2026-12-22.md`.
- Bench rows: `OTGW-field-data/_comms/bench-request-838-rc3.md`, part C.
