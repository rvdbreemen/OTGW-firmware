---
id: "ADR-353"
title: "Remote telemetry upload retries with backoff up to half of the buffer time, per-unit random jitter, a spread after recovery and a rate-limited catch-up (amends ADR-317)"
status: "Accepted"
date: "2026-12-17"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-299"
  - "ADR-302"
  - "ADR-315"
  - "ADR-317"
  - "ADR-417"
  - "ADR-418"
  - "ADR-419"
topics:
  - "remote-telemetry"
  - "upload-retry"
  - "backoff"
  - "jitter"
  - "catch-up"
  - "rate-limit"
aliases:
  - "robust upload"
  - "backoff up to half of the buffer"
  - "thundering herd after server recovery"
  - "catch-up burst token bucket"
components:
  - "Remote telemetry upload retry schedule"
  - "Remote telemetry catch-up pacing"
symbols:
  - "backoffMs"
  - "BACKOFF_MAX_MS"
  - "BACKOFF_STEPS"
  - "REMOTE_TELEMETRY_UPLOAD_GAP_MS"
  - "remoteTelemetryBackoff"
  - "remoteTelemetryResume"
  - "platformHardwareRandom"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-353 Remote telemetry upload retries with backoff up to half of the buffer time, per-unit random jitter, a spread after recovery and a rate-limited catch-up (amends ADR-317)

## Status

Accepted, 2026-12-17.

Amended by ADR-419 (Accepted 2026-12-26): rules 1, 2 and 9: every wait is at most 10 minutes, the calculation per buffer goes away, and Retry-After is not read.

Amended by ADR-418 (Accepted 2026-12-26): rule 2, the row for a 400: the waits after the first and the second refusal are 5 to 6 and 9 to 10 minutes. It changes no other wait.

## Status History

```yaml
status_history:
  - date: 2026-12-17
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal (coordinator order 2026-12-17, relaying Robert's CLI words)
    changed_via: adr-kit
  - date: 2026-12-17
    status: Accepted
    changed_by: Robert van den Breemen (decision), applied by OTGW coordinator
    reason: "Robert 2026-12-17 interactive CLI answer A: accepteer on the corrected text (Opus reader: first read BLOCKING rule 7 fixed; second read NOT BLOCKING WITH NOTES fixed in 8ad448aa6)"
    changed_via: adr-kit lifecycle
```

## Context

Terms: OTGW (OpenTherm Gateway), PSRAM (external RAM on the ESP32-S3), TLS (Transport Layer Security), PB (PocketBase, the collection point on the NAS), NAT (network address translation), IP (Internet Protocol address), RNG (random number generator), EMA (exponential moving average), AC (acceptance criterion), CF (Cloudflare), CLI (command line interface), DNS (domain name system), ESP (the ESP32-S3 chip), GET (the HTTP read method), HTTP (hypertext transfer protocol), IDF (the Espressif IoT development framework), INDEX (the daily report file INDEX.md), MAC (media access control address), NAS (network attached storage), RAM (random access memory), README (the file README.md), REST (representational state transfer, the web API), TASK (the prefix of a backlog task id), TCP (transmission control protocol), UI (user interface).

Robert, 2026-12-17 (CLI, relayed by the coordinator): failed uploads should keep repeating for a while with exponential backoff so that units do not get in each other's way; the jitter must be random per unit; when a server has been away, the units must not all upload at once after recovery; the backoff may exceed 15 minutes, up to 50 % of the buffer capacity; a unit that has to catch up may upload several records close together, but must leave room for other units and rate-limit itself. Robert's words are quoted as relayed; the original message was not seen by otgw-architect.

What the code does at origin/dev 8b976ac65 (read, not run):
- The retry wait is `backoffMs()` (`RemoteTelemetryPolicy.h:31-35`): 60 s, doubling, `BACKOFF_STEPS` 6 so the base tops out at 64 minutes, capped by `BACKOFF_MAX_MS` 15 minutes (`:26`), each wait spread over 50 to 100 % of its base (equal jitter) from `platformHardwareRandom()` (`RemoteTelemetryDevice.h:1706-1708`). A blocked gateway uses `BACKOFF_PAUSE_MAX_MS` 60 minutes (`RemoteTelemetryPolicy.h:27`, `RemoteTelemetryDevice.h:1737`); a uid clash (409) uses the 15 minute cap (`:1705`, `:2086`). ADR-317 Part A sets the block to 15 minutes; it sits on a lane commit (5d34836cf, on no branch, read with `git branch -a --contains`) and is not on dev: at dev a block still waits up to 60 minutes. The same commit carries Robert's TASK-3213 P2, "about 20 uploads a minute" (gap 3000 ms): R = 24 below is above that wish (open question).
- The header comment of `RemoteTelemetryPolicy.h:8-11` (5 minutes, cap 24 hours, 0 to 20 % stretch) is stale against the constants at `:21-28`.
- A failed upload keeps the record and the cursor (`RemoteTelemetryDevice.h:2062-2063`), then the unit waits, logs in on a fresh connection (`:2079-2089`, `:1294-1302`) and, when the login answers 200, `remoteTelemetryResume()` sets the backoff step back to 0 (`:1692`). An upload that fails right after a good login therefore starts again at step 0: a server whose login works but whose batch route fails never lets the wait grow past 30 to 60 s. Verified by reading; not reproduced.
- `classify()` maps 429 and every 5xx or timeout to "service unreachable" (`RemoteTelemetryPolicy.h:46-51`), and a heap that is too low skips the attempt for 30 s without a backoff step (`RemoteTelemetryDevice.h:1161`).
- The drain gap is a fixed `REMOTE_TELEMETRY_UPLOAD_GAP_MS` 2000 (`:2029`, `:2049`): at most 30 uploads a minute, one TLS connection per record (`remoteTelemetryUpload`, `:1228-1231`; `c.stop(st > 0)` at `:1268` keeps the TLS session ticket only when `CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS` is set, `:142-150`, `:175-183`; no build setting in the repository sets it and TASK-3324 is still open, so a full handshake per record is assumed here), no jitter, no fleet awareness. The request headers already say `Connection: keep-alive` (`:987-999`), so one reused connection for a burst is possible at the HTTP level.
- The ring is 1536 KB (`REMOTE_TELEMETRY_RING_PSRAM`, `:1316`) with a 20 byte header per entry (`RecRing.h:25`); a full ring evicts the oldest entry first (ADR-315). Boards without PSRAM have no upload at all (`:1873`).

What the data say (daily report 17 Dec 2026, 12 units, 24.1 h, local files; counts quoted from the reports, not re-derived except the rates):
- Records are not one per minute in practice. The gaps between record start times (`t0`) have a median of 3.3 s (yfhd), 5.0 s (22he) and 12.8 s (iyo7). The 60 s timer at `RemoteTelemetryDevice.h:227` and `:2037` is only one of several close triggers (`:470`, `:549` and others not read). So the steady upload rate is about 5 to 18 requests a minute per unit, and the catch-up gap of 30 a minute is only 1.6 to 6 times that.
- Payload per record is 639 to 968 bytes (decoded base64), 3.1 to 13.8 KB a minute per unit. With the 20 byte entry header the full ring holds about 110 minutes (yfhd, vuon, wenu) to about 490 minutes (iyo7) of data; half of it is about 55 to 245 minutes (the clamp of rule 1 stops it at 240). Today's 15 minute cap is 3 to 14 % of the buffer time.
- Upload failures per unit per day: 22he 44, rexa 24, yfhd 24, ksh5 21, qtoe 19, 2pcj 18, 3sbc 18. The paused periods end after 35 to 61 s in almost every case (one of 129 s), which is the first backoff step: these are short blips, not long outages. On 11 and 12 Dec the "upload failed" times of the seven units sit in the same 2 seconds: 18 groups on 11 Dec (one with all seven units) and 28 groups on 12 Dec (nine with all seven); cause not named (`daily_2026-12-11/INDEX.md:35`, `daily_2026-12-12/INDEX.md:41`). So failures are correlated across units.
- The 502 and 400 answers seen on 11 Dec belong to the dashboard's pull route (GET `/batches`, a 24 h window), not to unit uploads; they are no evidence about upload load. Cause on the server side: hypothesis, not verified.

What the collection point enforces (read): PocketBase rate limits per client IP (the real IP comes from `CF-Connecting-IP`): `batches:create` 30 per 60 s, `devices:create` 3, `auth-with-password` 5, `/api/` 120 per 60 s (`tools/remote-telemetry/pocketbase/pb_migrations/1763100000_otgw_recorder.js:78-86`); a burst of 40 got 30 accepted and 10 refused with 429 (`pocketbase/README.md:185`). There is no limit across units and no `Retry-After` handling in the firmware. Not verified: whether PocketBase sends `Retry-After` with a 429, whether its window is fixed or sliding, and what request rate the NAS and the tunnel carry. Two units behind one IP (one household, or a carrier NAT) share the 30 a minute; today's 2 s gap uses all of it.

## Decision

Part A: the retry schedule.
1. **Cap by buffer time.** A failed or unreachable upload backs off with the existing ladder (base 60 s doubling, equal jitter) extended to `BACKOFF_STEPS` 8 (base up to 256 minutes) and capped at `capMs = clamp(ringBytes / 2 / bytesPerMs, 15 minutes, 240 minutes)`. `bytesPerMs` is the measured rate at which entries are appended to the ring, an EMA over the last 60 minutes; before 10 minutes of data exist the cap is 15 minutes. Half the buffer time, measured per unit, is Robert's rule; the 240 minute ceiling and the 15 minute floor are open parameters.
2. **The long cap is for server-side silence only; everything else keeps 15 minutes.** The cap `capMs` applies when the service does not answer: no answer, timeout, 429, 5xx (the outcome `OUT_DOWN` of `classify()`, also when the login probe or the token refresh gets it). A low local heap is not a server outcome either: it is stopped by the heap gate before the connect and waits 30 seconds (table). The connect itself does not tell its failures apart today (TCP refused, DNS, timeout, TLS setup and certificate errors all return false and become `OUT_DOWN`, `RemoteTelemetryDevice.h:1175-1185`, `:1232`), so they all get `capMs`; splitting them would be a separate change, not part of this decision. The other outcomes (401, 403, 400, 409, block) keep the 15 minute cap, because a server that answers is no reason to hold a unit back for hours. A gateway that the maintainer blocked or paused still polls at most every 15 minutes (ADR-317 Part A). This amends ADR-317 only where it says 15 minutes for the unreachable case, and the 15 minute rule of TASK-2901 (`RemoteTelemetryPolicy.h:21-22`, `RemoteTelemetryDevice.h:1704`). It does not touch ADR-299: its Must Not sentence is about a blocked gateway only (ADR-299:158-159). Clarification of 2026-12-19, found by otgw-dev-2 in the code and adding no rule, number or threshold: a 503 whose JSON `message` field starts with `otgw-` is an answer of our own ingest gate, not silence, so it keeps the 15 minute cap like the other answers; a 503 without that marker (a proxy or tunnel page) stays in the group of rule 2 that gets `capMs`.

   | Outcome (code) | Wait cap | Counts a step |
   |---|---|---|
   | No answer, timeout, 429, 5xx (`OUT_DOWN`), login probe or token refresh failing this way | `capMs` (new) | yes |
   | Low local heap before the attempt (constant `:1161`, gates `:1168` and `:1107`, applied at `:1706-1709`) | 30 s fixed | no |
   | 401 or 403 (`OUT_AUTH`), token cleared | 15 min | yes |
   | 400 (`OUT_REFUSED`): the first two refusals keep the record and back off; the third gives the record up, counts it lost and does not back off (`:2014-2026`, `:2065`) | 15 min | yes, first two |
   | 409 uid clash on the login probe (`:2086`); on the upload path a login 409 comes back as `OUT_DOWN` (`:1289`) and would get `capMs` | 15 min, `maxWait` (probe only) | yes |
   | Blocked gateway (`:1737`) | 60 min at dev, 15 min with ADR-317 Part A | yes (`:1738`) |
   | Own network down (`:2072`) | no backoff, probe at once when the network is back | no |

   The 401 and 403 row holds on the upload path; the login probe does not classify and sends every status other than 200 and 409 to "service unreachable" (`:2087`), so the implementation must classify there. Not in the table: a refresh that answers 401 or 403 clears the token and does not back off (`:2095`). The rows are read from the code, not run.
3. **Reset only on a stored record.** The backoff step goes back to 0 when an upload was accepted (200, or a duplicate the server already holds), not when a login succeeds. A login that works while the batch route fails keeps climbing.
4. **Failed attempts keep their meaning.** A skipped attempt for low local heap stays at 30 s and counts no step (table of rule 2). The 400 refusal rule (three tries, then lost and counted, TASK-3363) is unchanged.

Part B: jitter per unit.
5. **Per-unit random source.** Every wait draws from a per-unit pseudo-random generator seeded once at boot from the factory MAC mixed with a hardware random value (`platformHardwareRandom()`). The seed is not stored, not sent and not the telemetry ID. Why: the telemetry ID is sent with every record, so a seed derived from it would let the server predict the schedule; the MAC alone repeats at every boot (the same phase every time); the hardware RNG alone is only fully random while the radio runs (ESP-IDF documentation, not checked here), which is not the case on a wired unit with WiFi off, so the MAC makes sure two units never start from the same seed. Equal jitter (50 to 100 % of the base) stays: it keeps a floor under the wait so a unit can never retry at once.

Part C: spread after recovery and catch-up.
6. **Start offset.** The first upload after a login that follows two or more failures starts after a random delay in `[0, 60 s]` from the per-unit generator of rule 5 (open parameter). Whether this is needed is decided by the simulation in the task: the offset is dropped only if, with the random waits of rule 5 alone, N = 100 units that recover at the same second stay under the ceiling of rule 8 in every 5 second window, counting the burst of rule 7 (N x B) and the logins (limit 5 a minute per IP).
7. **Catch-up with a token bucket.** While the ring holds an unsent backlog the unit may send up to B records back to back (proposal B = 5, at least 300 ms apart) on one reused TLS connection, then waits for tokens at a fixed rate of R records a minute (proposal R = 24, a gap of 2.5 s, the same for every unit). The tokens are scheduled: the next upload is due 2.5 s after the previous due time, not after the previous send, otherwise the 500 ms tick of the task loop (`:2035`) and the upload time stretch the gap to 2.5 to 3 s or more, and 24 a minute becomes 20 to 24, which leaves a heavy unit a net drain of 1.5 a minute (about 11 hours) instead of 5.5. There is no random factor on this gap: a factor on the sustained rate would lower it below the capture rate of a heavy unit (18.5 records a minute for yfhd, so any factor above 1.30 would keep the backlog from ever draining), while the spread between units comes from the random start of rule 6 and the random waits of rule 5. The per-IP limit is 30 a minute: one unit uses up to B + R = 29 of them in a 60 second window, so two units behind one IP can ask for 48 a minute sustained and up to 58 with both bursts; the collection point then answers 429, the burst ends at that first failure and the unit returns to the backoff of Part A. That is acceptable (nothing is lost, only delayed) but it is not "headroom for a second unit". A burst also ends when the heap gate of `RemoteTelemetryHeapGate.h` refuses or when a REST request is waiting (`restInFlightNow()`, `OTGW-firmware.h:410`; the task yields between records), so the web UI and the loop are not starved.
8. **Fleet ceiling is an open parameter.** Units do not know each other; the ceiling is met by the per-unit rate and the random spread, not by coordination. Worst case with all N units catching up at once is N x R requests a minute: N = 100 gives 2400 a minute (40 a second), against a steady state of about N x 10 = 1000 a minute (17 a second) from the field rates. Proposal for Robert: accept up to 2.4 times the steady-state rate for the time a catch-up lasts, and measure what the NAS carries before the beta (the simulator `tools/remote-telemetry/simulate_gateway.py` exists). The first seconds after a shared recovery add N x B requests (500 for N = 100) and N logins against the limit of 5 a minute per IP; the simulation reports both. This number is an estimate by the architect, not a measured limit.
9. **Retry-After.** A numeric `Retry-After` on a 429 or 503 is honoured when it is longer than the current wait, clamped to `capMs`; a missing one changes nothing. Not verified that PocketBase sends it.

## Decision Contract

### Must

- Keep every unsent record while the ring has room; the oldest entry is evicted first when the ring is full (ADR-315 unchanged).
- Draw every retry wait from the per-unit generator of rule 5, with equal jitter; never from the telemetry ID.
- Compute `capMs` from the measured append rate and the ring size; never from a constant per board.
- Stop a catch-up burst at the first failure and return to the backoff ladder.
- Keep the long cap (rule 1) for server-side silence only; a block, a stop, a uid clash, a 400 and a 401 or 403 keep the 15 minute cap (rule 2). A refresh or probe that gets no answer counts as silence.

### Must Not

- Send the seed, the MAC or the schedule anywhere.
- Raise the per-unit sustained rate above the proposed R or the burst above B without a new decision; the per-IP limit of the collection point is 30 a minute.
- Change what is collected, the consent text or the opt-in (ADR-302, ADR-299 stay as they are).
- Start a connection while the heap gate refuses.

### Exceptions

- None.

### Verification

- A host test of the schedule (pure functions in `RemoteTelemetryPolicy.h`, compiled by a test like `tests/test_remote_telemetry_policy.py`): the cap rule per measured rate, the reset rule, the token bucket, and a simulation of N = 100 units with the same outage end that counts the maximum concurrent starts, the request rate in a 5 second and a 60 second window, the logins per minute, and the drain time of a backlog for a unit that captures 18.5 records a minute, before and after (red on the current code, green on the change).
- The drain time of the heavy unit measured on a unit (a backlog of 1000 records, real loop), not only in the host simulation, because the loop tick and the upload time are not in the simulation.
- The unit-side cost counted from the code and the existing telnet line `seq ... HTTP ... in N ms` (`RemoteTelemetryDevice.h:1277`).
- A field row from remote telemetry after the beta: failure-to-recovery times per unit and the spread of first uploads after a shared failure.

## Alternatives Considered

- **A. Leave it as it is (15 minute cap, 2 s gap).** The ladder already doubles with equal jitter, and the failures of 17 Dec resolve at the first step. Rejected as the answer to Robert's rule: a long server outage then makes every unit retry every 7.5 to 15 minutes, and the reset-on-login rule lets a half-working server keep units at 30 to 60 s.
- **B. Full jitter (wait uniform in 0 to base).** Best spread in the literature, but a draw near zero retries at once and loads a server that just failed. Rejected for a fleet of correlated failures; equal jitter keeps a floor.
- **C. Several records per HTTP request.** Cuts the request rate most. Rejected here: it changes the wire format and the server schema (one `seq` and `t0` per batch, ADR-302 decode), a larger change than this ADR and not needed for the per-IP limit.
- **D. The server tells the unit when to come back (a poll interval or `Retry-After` for every reply).** Needs a server change and a protocol field; rule 9 takes the free part (honour it when present).
- **E. A cap larger than half the buffer.** Rejected by Robert's own rule: the unit must still have room when it reconnects.

## Consequences

**Positive:**

- After a long outage the units come back spread over half the cap instead of all within 15 minutes, and the server sees a bounded request rate.
- The ring rules and the refusal rule stay; see the Negative list for what a long cap does to loss.
- The retry cost on the unit drops: fewer TLS handshakes (a probe login plus an upload connection per cycle today) while the server is away.

**Negative:**

- More can be lost in a long outage. Today the worst-case loss starts when the outage plus 15 minutes exceeds the buffer time; with the cap at half the buffer time it starts when the outage plus half the buffer time does. For a 110 minute buffer (yfhd) the loss threshold drops from about 95 to about 55 minutes of outage, in the worst case of a wait that has just started. This is the price of Robert's rule that the cap may reach half the buffer.
- A recovered server is noticed later: up to `capMs` (55 to 240 minutes at the measured rates). Mitigation: the unit keeps room (half the ring), and a maintainer block or stop is still noticed within 15 minutes.
- Heavy units catch up slowly, and R = 24 is above Robert's TASK-3213 P2 of about 20 a minute: with R = 24 and a capture rate of 18.5 records a minute (yfhd) the net drain is 5.5 a minute, so a backlog of half the ring (about 1000 records) needs about 3 hours. With R = 30 it needs about 1.5 hours. This is the real trade between catch-up time and the per-IP limit; R is an open parameter.
- More state and a seed: about a dozen bytes of RAM and a small pure schedule module.
- TLS handshake peak heap on every attempt is unchanged and stays gated by the heap gate; a burst reuses one connection so it adds none. Risk: a burst that holds the connection longer; mitigation: at most B records, then close.

## Open Questions

- [x] Fleet ceiling and per-unit sustained rate R (proposal 24 a minute, burst 5): Robert answered "accepteren met advies" (R = 24, B = 5, ceiling 2.4 times steady, cap clamp 15 to 240 minutes, release 2.0.0) on 2026-12-17, interactive, relayed by BlueFlame at 23:36 and by the coordinator, before the second read changed rule 7. His confirm of the corrected text is pending. Still open: R = 24 against the earlier wish of about 20 a minute (TASK-3213 P2), and the NAS load to be measured before the beta. - **Answered 2026-12-17 by Agent: Claude (otgw-architect), recording Robert:** Resolved. Robert, interactive CLI, 2026-12-17 about 23:55 (relayed by the coordinator at 23:58), on the corrected text of 8ad448aa6: "A: accepteer". Decided: R = 24 a minute (above the earlier wish of about 20, TASK-3213 P2, accepted), B = 5, fleet ceiling 2.4 times steady (architect estimate, not measured). Measuring the NAS load before the beta is an acceptance criterion of TASK-3516, not an open question.
- [x] The ceiling of the cap (proposal 240 minutes) and the floor (15 minutes): Robert's relayed answer takes the clamp 15 to 240 minutes as proposed; his confirm of the corrected text is pending. - **Answered 2026-12-17 by Agent: Claude (otgw-architect), recording Robert:** Resolved. Robert, interactive CLI, 2026-12-17 about 23:55 (relayed by the coordinator at 23:58), on the corrected text of 8ad448aa6: "A: accepteer". Decided: capMs clamp 15 to 240 minutes.
- [x] Is the start offset of rule 6 needed (decided by the simulation, Robert confirms). - **Answered 2026-12-17 by Agent: Claude (otgw-architect), recording Robert:** Resolved as a procedure, not as a number. Robert, interactive CLI, 2026-12-17 about 23:55 (relayed by the coordinator at 23:58), on the corrected text of 8ad448aa6: "A: accepteer". The start offset of rule 6 stays as written: the simulation in TASK-3516 decides whether it is kept (criterion in rule 6); no further decision by Robert is needed unless the simulation fails.
- [x] Release: 2.0.0 or 2.1.0 (the upload path is experimental and opt-in, ADR-302): Robert's relayed answer says 2.0.0; his confirm of the corrected text is pending. - **Answered 2026-12-17 by Agent: Claude (otgw-architect), recording Robert:** Resolved. Robert, interactive CLI, 2026-12-17 about 23:55 (relayed by the coordinator at 23:58), on the corrected text of 8ad448aa6: "A: accepteer". Decided: release 2.0.0.

## Related Decisions

- **ADR-317**: Part A (15 minutes) is amended for the unreachable case only; Part B (remote stop and resume) is unchanged.
- **ADR-299**: not amended. Its Must Not sentence concerns a blocked gateway and is already replaced by ADR-317; this ADR keeps 15 minutes for a block and a stop. Related, not amended.
- **ADR-315**: the ring and its eviction rule are unchanged; its size now sets the cap.
- **ADR-302**: collection, consent and the PSRAM gate are unchanged.
- **ADR-300 and ADR-330**: a burst must not starve REST or the WiFi supervisor; the heap gate and the yield between records are part of the decision.

## References

- `src/OTGW-firmware/RemoteTelemetryPolicy.h:21-51`, `RemoteTelemetryDevice.h:227`, `:1161`, `:1228-1290`, `:1316`, `:1692`, `:1699-1716`, `:1737`, `:2017-2026`, `:2029-2100` (origin/dev 8b976ac65; unchanged at 7c3516860, second read), `:987-999`, `:1268`, `:2072-2096`.
- ADR-299:158-159, ADR-317:104-110, commit 5d34836cf and TASK-3213 P2 (task note of 2026-12-03).
- `tools/remote-telemetry/pocketbase/pb_migrations/1763100000_otgw_recorder.js:78-86`, `tools/remote-telemetry/pocketbase/README.md:185`.
- Field data (local files): `OTGW-field-data/remote-telemetry/daily_2026-12-17/INDEX.md`, `daily_2026-12-11/INDEX.md:35`, `daily_2026-12-12/INDEX.md:41`.
- Implementation task: TASK-3516 (created with this ADR; implementation starts only after Robert accepts the ADR).
