---
id: "ADR-325"
title: "rest_max_inflight reports what the memory rule admits now, and the web UI follows every health answer (amends ADR-300)"
status: "Accepted"
date: "2026-12-05"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-300"
  - "ADR-184"
  - "ADR-165"
topics:
  - "rest-api"
  - "admission control"
  - "webui"
  - "backpressure"
aliases:
  - "ADR-300 B2"
  - "advertised inflight"
  - "TASK-3230"
components:
  - "rest_max_inflight"
  - "v2 API queue limit"
symbols:
  - "restAdvertisedInflight"
  - "applyRestLimit"
  - "setLimit"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-325 rest_max_inflight reports what the memory rule admits now, and the web UI follows every health answer (amends ADR-300)

## Status

Accepted, 2026-12-05.

Guideline-level per ADR-080, like ADR-300: the host test named under Verification compiles the real functions and is
the gate; it is not wired into evaluate.py. On acceptance this ADR amends ADR-300 in the four places listed under
Decision; ADR-300's rule, its constants and its cap of 4 do not change.

## Status History

```yaml
status_history:
  - date: 2026-12-05
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-05
    status: Accepted
    changed_by: "User: Robert van den Breemen (DM 1578643907988693096)"
    reason: "Accepted: Robert van den Breemen answered verbatim 'A' in DM 1578643907988693096 (2026-12-05 06:27 local) to question DM 1578643396682326089 (A: accept ADR-325 as written, all four ADR-300 places; the question stated acceptance with his words and DM id); route chosen earlier by 'A' in DM 1578640062177083413 to DM 1578630923279138818; recorded by Agent: Claude (otgw-architect)"
    changed_via: adr-kit lifecycle
```

## Context

Terms: HTTP (Hypertext Transfer Protocol), API (application programming interface), REST (the device's HTTP API),
GET (the HTTP read method), KB (kilobyte, 1024 B), OTGW (OpenTherm Gateway), UI (user interface), DM (Discord direct message), PSRAM (external pseudo-static
RAM), TASK (a backlog task id). Evidence labels: *measured* = from a bench run, with its ledger line; *read* = read in
the source on `origin/dev` 3160e6a5f.

ADR-300 (Accepted 2026-11-26) admits a REST request by memory need, up to 4 in flight, and tells the web UI how many
calls to keep in flight through `rest_max_inflight` in `GET /api/v2/health`. It fixed that number to the compile-time
ceiling, read once:

- Decision item 5: "The device reports its cap as `rest_max_inflight` ... The v2 UI reads it once at start".
- Must: "Report `rest_max_inflight` (the compile-time `REST_MAX_INFLIGHT`)" and "take the queue size from
  `rest_max_inflight`, read once at start".
- Exceptions, last bullet: a prerelease build reports the effective base cap (`restCapBase()`, the `restcap` switch).

The bench of build 557 showed that the ceiling is not what the device admits at that moment:

- *measured* (ledger `OTGW-field-data/_builds/2.0.0-beta.557+c4461e3.md`, bench-tester 2026-12-05 05:34, .63 and .76):
  "health rule 0/20 mismatch" on each unit, so 0 mismatches in 40 samples between the health value and the rule.
- *measured* (TASK-3230 notes, bench #5 on .63 with the code before this change): 40 of 40 steady-state samples had a
  free heap of 19736 to 22240 B, below the rule's 22528 B, while the device still told the page 4. The page met up to
  13 refusals in about 40 requests per load. Setting the cap to 2 instead of 4 gave the same refusals (`gate_cap` 0).
  Most refusals were booked as `gate_block`: the largest free block fell below 8192 B while the first request held
  its buffer (lowest block 6644 B).
- *read*: below `REST_BUSY_MIN_MAXBLOCK` (4096 B) the device does not even send the 503 but closes the connection
  (`src/OTGW-firmware/restAPI.ino:285-289`, TASK-2910).

So a page that obeyed the reported 4 kept sending requests the rule was bound to refuse. The fix is in the code on
`origin/dev` (TASK-3230, commit 60fafc575). Build 557 (c4461e3) carries the same change as lane commit a5d28ec14
(same added and removed lines in `restAPI.ino` and `v2.js`, compared 2026-12-05). ADR-300's text no longer matches it. This ADR brings the record in line.

## Decision

**Decision maker:** Robert van den Breemen (maintainer). The coordinator asked by DM 1578630923279138818
(2026-12-05T04:35:41Z, 05:35 local) whether the last Exceptions bullet of ADR-300 may be replaced, with A "Ja,
amendement op ADR-300 via adr-kit, jij tekent", B "Nee, aparte nieuwe ADR die ADR-300 amendeert" and C "Nee, laat
ADR-300 zoals het is en documenteer het alleen in de taaknotities". Robert answered verbatim "A" in DM
1578640062177083413 (2026-12-05T05:12:00Z, 06:12 local). The coordinator reports that BlueFlame read the Discord reply
reference of that message and that it answers question 1578630923279138818; otgw-architect read both messages back
through the Discord API on 2026-12-05; that read does not show the reply reference, so otgw-architect did not
check it.

How A is carried out: in this repository an amendment to an Accepted ADR is a new ADR that amends it (ADR-321
amends ADR-262), because an Accepted ADR stays unchanged and adr-kit has no command that edits one. This ADR is that
amendment, made with adr-kit and signed by Robert at acceptance. Its content is the one bullet he was shown, plus the
three ADR-300 lines that say the same thing the other way (see "Scope beyond the shown bullet" below).

`rest_max_inflight` in `GET /api/v2/health` reports the number of API calls the memory rule admits at the moment of
the health answer, and the web UI follows every health answer:

1. The device reports the base cap (`REST_MAX_INFLIGHT`, 4; a prerelease build: the `restcap` override,
   `restCapBase()`) while the largest free internal block is at least `REST_RULE_BNEED` (8192 B) and the free internal
   heap is at least `REST_RULE_FNEED_BASE` + `REST_RMAX` (8192 + 14336 = 22528 B); otherwise it reports 1. The rule,
   the constants and the cap of ADR-300 stay as they are.
2. The value is the verdict `restEffectiveInflightCap()` gives with one request in flight, so the device never tells
   the page more than it admits for any count of 1 or more. The bypass values (`REST_MAX_INFLIGHT` at most 1 or 255),
   the TASK-2921 starved key and the prerelease old-rule A/B arm follow `restEffectiveInflightCap()` the same way.
3. The v2 UI applies `rest_max_inflight` from every `/api/v2/health` answer it gets, not once at start. It still takes
   only an integer from 1 to 8, and keeps 2 when the field is missing.
4. This amends ADR-300 in four places: Decision item 5 ("reads it once at start"), the Must line "Report
   `rest_max_inflight` (the compile-time `REST_MAX_INFLIGHT`)", the Must line "read once at start", and the last
   Exceptions bullet. Read those four as this Decision.

```c
// restAPI.ino:128-143 (TASK-3230), the shape of the reported value
static inline uint8_t restAdvertisedInflight() {
  if (REST_MAX_INFLIGHT <= 1 || REST_MAX_INFLIGHT >= 255) return REST_MAX_INFLIGHT;
  if (restForceStarved()) return 1;
  // ... read maxblock and freeheap through the platform shims; prerelease A/B arm as in restEffectiveInflightCap()
  return (restRuleVerdict(mb, fh, rmax) == RGR_NONE) ? restCapBase() : 1;
}
```

### Scope beyond the shown bullet

The DM showed Robert one bullet. Replacing only that bullet would leave ADR-300's Decision item 5 and two Must lines
saying "compile-time" and "read once", which contradict the code and the new bullet. This ADR therefore also restates
those three lines. They change no rule and no number; they say the same thing as the bullet. Robert sees all four in
this text before he signs; if he wants only the bullet, Open Question 1 records that.

## Decision Contract

### Must

- Report `rest_max_inflight` as `restAdvertisedInflight()` (`restAPI.ino:128-143`), written at
  `restAPI.ino:3910`, with the verdict from `restRuleVerdict()` (`restGateDiag.h:33`).
- Keep `restAdvertisedInflight()` equal to `restEffectiveInflightCap()` with one request in flight, for every heap
  value and every build (stable and prerelease).
- In `v2.js`, call `applyRestLimit(h)` on every `/api/v2/health` answer (`v2.js:2475-2478`, called in `fetchConn`);
  `setLimit()` takes only an integer 1 to 8 (`v2.js:55-57`), and the queue starts at 2 (`v2.js:28`).
- Keep the 503 retry with backoff in the UI: between two health answers the memory can still drop.
- Describe the field as in this Decision in `docs/api/README.md` (the `rest_max_inflight` row) and
  `docs/api/openapi.yaml` (`rest_max_inflight` under the health schema). Done in the docs commit next to this ADR;
  before it both said the field was the fixed number of calls the device serves ("4 in a stable build").

### Must Not

- Report the compile-time ceiling when the rule would refuse a second request.
- Report more than `restEffectiveInflightCap()` admits for any in-flight count of 1 or more.
- Change ADR-300's rule, `REST_MAX_INFLIGHT`, `REST_RULE_BNEED`, `REST_RULE_FNEED_BASE`, `REST_RMAX`, the ADR-188
  send cap or `WEB_FILE_MAX_INFLIGHT` under this ADR.

### Exceptions

- A prerelease build reports its `restcap` override in place of `REST_MAX_INFLIGHT` when the rule admits (item 1),
  and its `restrmax` value in place of `REST_RMAX`; a stable build compiles without those switches (ADR-300).

### Verification

- Host test `tests/test_rest_advertised_inflight_3230.py` (the ADR-080 gate of this ADR). It cuts the real
  `restAdvertisedInflight()` and `restEffectiveInflightCap()` out of `restAPI.ino`, compiles them as a stable and a
  prerelease build, and checks: advertised equals the cap with one in flight; advertised never exceeds the cap for 1
  to 4 in flight; base cap only at maxblock >= 8192 and freeheap >= 22528, else 1; the starved key gives 1; the
  health writer line writes the advertised value. *measured* 2026-12-05 by otgw-architect: 4 tests OK on
  `origin/dev` 3160e6a5f; red (error, the function is absent) on `restAPI.ino` at 00f366d9e, the code before the
  change. TASK-3230 also records red on a mutant that reports the base cap ("4 != 1" on the .63 point).
  It fits as the gate: it compiles the real code, not a copy. Its limit: it checks the source line of the health
  writer, not the bytes on the wire.
- Web UI test `tests/webui/api-queue-limit-adr300.test.mjs`: *measured* 2026-12-05 by otgw-architect, 9 of 9 pass;
  TASK-3230 records 5 failures on the old `v2.js`. It checks that `applyRestLimit()` follows a later answer and that
  its one call site sits right after `healthSeen = true;` in `fetchConn`. That `fetchConn` runs on every health poll
  is checked by reading `v2.js`, not by a test.
- Bench (done, build 557, ledger line above): 0 mismatches between the health value and the rule in 40 samples.

## Alternatives Considered

- **B. A separate new ADR that amends ADR-300 (the DM's option B).** In this repository A and B lead to the same
  form, a new amending ADR; the coordinator tells Robert so when he asks Open Question 1. Robert answered A.
- **C. Leave ADR-300 as it is and document the change in task notes only.** Robert did not choose it. ADR-300 would
  then say "compile-time" and "read once" while the code does the opposite, and a later reader of the binding record
  would restore the old behaviour.
- **Keep the ceiling in the field and lower only the UI.** The page could estimate memory from other health fields.
  Rejected: the device already decides with the real numbers, and two copies of the rule would drift.

## Consequences

**Positive:**

- The page sends no more than the device admits at the last health answer. Refusals per page load, before against
  after, on different builds and boots (not a same-boot A/B): bench #5 on .63 before the change, up to 13 in about 40
  (TASK-3230 notes); build 557 after it (ledger), .63 2/37, 2/36, 27/56 and 4/39, .76 3/42, 2/46, 7/47 and 3/43,
  with page max in flight 3 at limit 4 on .76.
- The record matches the code: the health field means "admitted now", not "configured".

**Negative:**

- The value is a snapshot. Between two health answers the memory can fall, and refusals remain: one .63 load had 27
  in 56 (ledger, build 557). *Mitigation:* the UI keeps its 503 retry with backoff; the refusals at about 20 KB free
  come from the block floor while a request holds its buffer, which no reported number can foresee.
- The limit now moves during a page's life. Lowering it waits for free slots; raising it starts waiting requests at
  once (UI test "raising the limit starts waiting requests at once; lowering waits for free slots").
- Not measured: the 503 rate of a page with this change against one without it on the same boot; the bench gave
  per-load counts with the change only. The .63 per-load counts include one load of 27/56.
- The coordinator's brief named "no request above the page limit in 306"; otgw-architect did not find that figure in
  the build 557 ledger or the bench folders and does not claim it here.

## Open Questions

- [x] 1. Robert: acceptance of this ADR. It restates four ADR-300 lines (Decision item 5, two Must lines, the last
  Exceptions bullet), while the DM showed one bullet. Options: (A) accept as written, all four; (B) accept with the
  bullet only and leave the other three lines of ADR-300 contradicting the code; (C) do not accept. Recommendation:
  A, because the other three lines say the opposite of the bullet and the code.
  Form, for Robert to see before he signs: the DM offered A ("amendement op ADR-300 via adr-kit") and B ("aparte
  nieuwe ADR die ADR-300 amendeert"). In this repository both mean a new amending ADR (ADR-321 amends ADR-262), so
  this record is what A produces.
  — **Answered 2026-12-05 by User: Robert van den Breemen (DM 1578643907988693096):** A: accept as written, all four places. Robert van den Breemen, verbatim 'A', DM 1578643907988693096 (2026-12-05T05:27:17Z, 06:27 local), a Discord reply to the coordinator's question DM 1578643396682326089 (A all four places / B bullet only / C reject); reply reference read by BlueFlame via REST, message read back by otgw-architect

## Related Decisions

- **ADR-300 (REST admission by measured memory need, up to 4 in flight):** amended in the four places of Decision
  item 4. Its rule, constants, cap and verification stay.
- **ADR-184 (UI queue at 2 in flight):** already amended by ADR-300; the queue size now follows every health answer.
- **ADR-165 (REST and static-file cap 2):** superseded by ADR-300; named because the UI fallback of 2 comes from it.
- **ADR-188 (send cap of 4 connections):** unchanged.

## References

- TASK-3230 (ADR-300 B2), its notes of 2026-12-05 04:3x (otgw-dev) with the proposed bullet text.
- Commits 00f366d9e and 60fafc575 on `origin/dev` (TASK-3230); a5d28ec14 is the same B2 change in build 557.
- Ledger `OTGW-field-data/_builds/2.0.0-beta.557+c4461e3.md`, bench-tester lines of 2026-12-05 05:34; bench folders
  `OTGW-field-data/bench-63/2026-12-05_557_c4461e3` and `OTGW-field-data/bench-76/2026-12-05_557_c4461e3`.
- DM 1578630923279138818 (question) and DM 1578640062177083413 (answer "A").
- HTTP 503 and Retry-After, which the UI's retry relies on: RFC 9110 section 15.6.4,
  https://www.rfc-editor.org/rfc/rfc9110#name-503-service-unavailable
- Source: `src/OTGW-firmware/restAPI.ino:102-143`, `:285-289`, `:3910`; `src/OTGW-firmware/restGateDiag.h:24-37`;
  `src/OTGW-firmware/data/v2.js:28`, `:55-57`, `:2475-2478`.
