---
id: "ADR-353"
title: "Remote telemetry upload retries with backoff up to half of the buffer time, per-unit random jitter, a spread after recovery and a rate-limited catch-up (amends ADR-317 and ADR-299)"
status: "Proposed"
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

# ADR-353 Remote telemetry upload retries with backoff up to half of the buffer time, per-unit random jitter, a spread after recovery and a rate-limited catch-up (amends ADR-317 and ADR-299)

## Status

Proposed, 2026-12-17. Not accepted: Robert accepts, after a second reader. The numbers marked "open parameter" are proposals for Robert, not decisions.

## Status History

```yaml
status_history:
  - date: 2026-12-17
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal (coordinator order 2026-12-17, relaying Robert's CLI words)
    changed_via: adr-kit
```

## Context

Terms: OTGW (OpenTherm Gateway), PSRAM (external RAM on the ESP32-S3), TLS (Transport Layer Security), PB (PocketBase, the collection point on the NAS), NAT (network address translation), IP (Internet Protocol address), RNG (random number generator), EMA (exponential moving average), AC (acceptance criterion).

Robert, 2026-12-17 (CLI, relayed by the coordinator): failed uploads should keep repeating for a while with exponential backoff so that units do not get in each other's way; the jitter must be random per unit; when a server has been away, the units must not all upload at once after recovery; the backoff may exceed 15 minutes, up to 50 % of the buffer capacity; a unit that has to catch up may upload several records close together, but must leave room for other units and rate-limit itself. Robert's words are quoted as relayed; the original message was not seen by otgw-architect.

What the code does at origin/dev 8b976ac65 (read, not run):
- The retry wait is `backoffMs()` (`RemoteTelemetryPolicy.h:31-35`): 60 s, doubling, `BACKOFF_STEPS` 6 so the base tops out at 64 minutes, capped by `BACKOFF_MAX_MS` 15 minutes (`:26`), each wait spread over 50 to 100 % of its base (equal jitter) from `platformHardwareRandom()` (`RemoteTelemetryDevice.h:1706-1708`). While the upload is paused (blocked, uid clash) the cap is `BACKOFF_PAUSE_MAX_MS` 60 minutes (`RemoteTelemetryPolicy.h:27`, `RemoteTelemetryDevice.h:1737`). ADR-317 Part A sets that to 15 minutes; the coordinator reports it as committed on a lane (5d34836cf) and it is not on dev: at dev the paused cap is still 60 minutes.
- The header comment of `RemoteTelemetryPolicy.h:8-11` (5 minutes, cap 24 hours, 0 to 20 % stretch) is stale against the constants at `:21-28`.
- A failed upload keeps the record and the cursor (`RemoteTelemetryDevice.h:2062-2063`), then the unit waits, logs in on a fresh connection (`:2079-2089`, `:1294-1302`) and, when the login answers 200, `remoteTelemetryResume()` sets the backoff step back to 0 (`:1692`). An upload that fails right after a good login therefore starts again at step 0: a server whose login works but whose batch route fails never lets the wait grow past 30 to 60 s. Verified by reading; not reproduced.
- `classify()` maps 429 and every 5xx or timeout to "service unreachable" (`RemoteTelemetryPolicy.h:46-51`), and a heap that is too low skips the attempt for 30 s without a backoff step (`RemoteTelemetryDevice.h:1161`).
- The drain gap is a fixed `REMOTE_TELEMETRY_UPLOAD_GAP_MS` 2000 (`:2029`, `:2049`): at most 30 uploads a minute, one TLS connection per record (`remoteTelemetryUpload`, `:1228-1231`, `c.stop` at `:1268`), no jitter, no fleet awareness.
- The ring is 1536 KB (`REMOTE_TELEMETRY_RING_PSRAM`, `:1316`) with a 20 byte header per entry (`RecRing.h:25`); a full ring evicts the oldest entry first (ADR-315). Boards without PSRAM have no upload at all (`:1873`).

What the data say (daily report 17 Dec 2026, 12 units, 24.1 h, local files; counts quoted from the reports, not re-derived except the rates):
- Records are not one per minute in practice. The gaps between record start times (`t0`) have a median of 3.3 s (yfhd), 5.0 s (22he) and 12.8 s (iyo7). The 60 s timer at `RemoteTelemetryDevice.h:227` and `:2037` is only one of several close triggers (`:470`, `:549` and others not read). So the steady upload rate is about 5 to 18 requests a minute per unit, and the catch-up gap of 30 a minute is only 1.6 to 6 times that.
- Payload per record is 639 to 968 bytes (decoded base64), 3.1 to 13.8 KB a minute per unit. With the 20 byte entry header the full ring holds about 110 minutes (yfhd, vuon, wenu) to about 490 minutes (iyo7) of data; half of it is about 55 to 245 minutes. Today's 15 minute cap is 3 to 14 % of the buffer time.
- Upload failures per unit per day: 22he 44, rexa 24, yfhd 24, ksh5 21, qtoe 19, 2pcj 18, 3sbc 18. The paused periods end after 35 to 61 s in almost every case (one of 129 s), which is the first backoff step: these are short blips, not long outages. On 11 and 12 Dec the "upload failed" times of the seven units sit in the same 2 seconds: 18 groups on 11 Dec (one with all seven units) and 28 groups on 12 Dec (nine with all seven); cause not named (`daily_2026-12-11/INDEX.md:35`, `daily_2026-12-12/INDEX.md:41`). So failures are correlated across units.
- The 502 and 400 answers seen on 11 Dec belong to the dashboard's pull route (GET `/batches`, a 24 h window), not to unit uploads; they are no evidence about upload load. Cause on the server side: hypothesis, not verified.

What the collection point enforces (read): PocketBase rate limits per client IP (the real IP comes from `CF-Connecting-IP`): `batches:create` 30 per 60 s, `devices:create` 3, `auth-with-password` 5, `/api/` 120 per 60 s (`tools/remote-telemetry/pocketbase/pb_migrations/1763100000_otgw_recorder.js:78-86`); a burst of 40 got 30 accepted and 10 refused with 429 (`pocketbase/README.md:185`). There is no limit across units and no `Retry-After` handling in the firmware. Not verified: whether PocketBase sends `Retry-After` with a 429, whether its window is fixed or sliding, and what request rate the NAS and the tunnel carry. Two units behind one IP (one household, or a carrier NAT) share the 30 a minute; today's 2 s gap uses all of it.

## Decision

Part A: the retry schedule.
1. **Cap by buffer time.** A failed or unreachable upload backs off with the existing ladder (base 60 s doubling, equal jitter) extended to 9 steps (base up to 256 minutes) and capped at `capMs = clamp(ringBytes / 2 / bytesPerMs, 15 minutes, 240 minutes)`. `bytesPerMs` is the measured rate at which entries are appended to the ring, an EMA over the last 60 minutes; before 10 minutes of data exist the cap is 15 minutes. Half the buffer time, measured per unit, is Robert's rule; the 240 minute ceiling and the 15 minute floor are open parameters.
2. **Blocked, stopped and the refresh keep 15 minutes.** A gateway that the maintainer blocked or paused still polls at most every 15 minutes (ADR-317 Part A), so a lifted block is noticed within about 15 minutes. The long cap applies only to an unreachable service (no answer, timeout, 429, 5xx, a TLS or heap failure of the connect). This amends ADR-317 Part A ("15 minutes" for the unreachable case) and the ADR-299 Must Not sentence only for the unreachable case.
3. **Reset only on a stored record.** The backoff step goes back to 0 when an upload was accepted (200, or a duplicate the server already holds), not when a login succeeds. A login that works while the batch route fails keeps climbing.
4. **Failed attempts keep their meaning.** A skipped attempt for low local heap stays at 30 s and counts no step. A 4xx refusal rule (three tries, then lost and counted, TASK-3363) is unchanged.

Part B: jitter per unit.
5. **Per-unit random source.** Every wait draws from a per-unit pseudo-random generator seeded once at boot from the factory MAC mixed with a hardware random value (`platformHardwareRandom()`). The seed is not stored, not sent and not the telemetry ID. Why: the telemetry ID is sent with every record, so a seed derived from it would let the server predict the schedule; the MAC alone repeats at every boot (the same phase every time); the hardware RNG alone is only fully random while the radio runs (ESP-IDF documentation, not checked here), which is not the case on a wired unit with WiFi off, so the MAC makes sure two units never start from the same seed. Equal jitter (50 to 100 % of the base) stays: it keeps a floor under the wait so a unit can never retry at once.

Part C: spread after recovery and catch-up.
6. **Start offset.** The first upload after a login that follows two or more failures starts after a random delay in `[0, 30 s]` (open parameter). Whether this is needed is decided by the simulation in the task: if the random waits of rule 5 alone keep the start rate under the ceiling, the offset is dropped.
7. **Catch-up with a token bucket.** While the ring holds an unsent backlog the unit may send up to B records back to back (proposal B = 5, at least 300 ms apart) on one reused TLS connection, then waits for tokens: the sustained rate is R records a minute with a random per-unit factor f in `[1.0, 1.5]` on the gap (proposal R = 24, gap 2.5 s x f; the 30 a minute per-IP limit then keeps at least 20 % headroom for a second unit on the same IP). The burst ends at the first failure, the connection is closed and the unit returns to the backoff of Part A. A burst also ends when the heap gate of `RemoteTelemetryHeapGate.h` refuses or when a REST request is waiting (the task yields between records), so the web UI and the loop are not starved.
8. **Fleet ceiling is an open parameter.** Units do not know each other; the ceiling is met by the per-unit rate and the random spread, not by coordination. Worst case with all N units catching up at once is N x R requests a minute: N = 100 gives 2400 a minute (40 a second), against a steady state of about N x 10 = 1000 a minute (17 a second) from the field rates. Proposal for Robert: accept up to 2.4 times the steady-state rate for the time a catch-up lasts, and measure what the NAS carries before the beta (the simulator `tools/remote-telemetry/simulate_gateway.py` exists). This number is an estimate by the architect, not a measured limit.
9. **Retry-After.** A numeric `Retry-After` on a 429 or 503 is honoured when it is longer than the current wait, clamped to `capMs`; a missing one changes nothing. Not verified that PocketBase sends it.

## Decision Contract

### Must

- Keep every unsent record while the ring has room; the oldest entry is evicted first when the ring is full (ADR-315 unchanged).
- Draw every retry wait from the per-unit generator of rule 5, with equal jitter; never from the telemetry ID.
- Compute `capMs` from the measured append rate and the ring size; never from a constant per board.
- Stop a catch-up burst at the first failure and return to the backoff ladder.
- Keep the unreachable-service cap (rule 1) separate from the blocked, stopped and refresh cap of 15 minutes (rule 2).

### Must Not

- Send the seed, the MAC or the schedule anywhere.
- Raise the per-unit sustained rate above the proposed R or the burst above B without a new decision; the per-IP limit of the collection point is 30 a minute.
- Change what is collected, the consent text or the opt-in (ADR-302, ADR-299 stay as they are).
- Start a connection while the heap gate refuses.

### Exceptions

- None.

### Verification

- A host test of the schedule (pure functions in `RemoteTelemetryPolicy.h`, compiled by a test like `tests/test_remote_telemetry_policy.py`): the cap rule per measured rate, the reset rule, the token bucket, and a simulation of N = 100 units with the same outage end that counts the maximum concurrent starts and the request rate in a window, before and after (red on the current code, green on the change).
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
- No change to what is lost: the ring rules and the refusal rule stay.
- The retry cost on the unit drops: fewer TLS handshakes (a probe login plus an upload connection per cycle today) while the server is away.

**Negative:**

- A recovered server is noticed later: up to `capMs` (55 to 245 minutes at the measured rates). Mitigation: the unit keeps room (half the ring), and a maintainer block or stop is still noticed within 15 minutes.
- Heavy units catch up slowly: with R = 24 and a capture rate of 18.5 records a minute (yfhd) the net drain is 5.5 a minute, so a backlog of half the ring (about 1000 records) needs about 3 hours. With R = 30 it needs about 1.5 hours. This is the real trade between catch-up time and the per-IP limit; R is an open parameter.
- More state and a seed: about a dozen bytes of RAM and a small pure schedule module.
- TLS handshake peak heap on every attempt is unchanged and stays gated by the heap gate; a burst reuses one connection so it adds none. Risk: a burst that holds the connection longer; mitigation: at most B records, then close.

## Open Questions

- [ ] Fleet ceiling and per-unit sustained rate R (proposal 24 a minute, burst 5): Robert decides, after a measure of what the NAS carries.
- [ ] The ceiling of the cap (proposal 240 minutes) and the floor (15 minutes).
- [ ] Is the start offset of rule 6 needed (decided by the simulation, Robert confirms).
- [ ] Release: 2.0.0 or 2.1.0 (the upload path is experimental and opt-in, ADR-302).

## Related Decisions

- **ADR-317**: Part A (15 minutes) is amended for the unreachable case; Part B (remote stop and resume) is unchanged.
- **ADR-299**: the Must Not sentence "backs off (up to 60 min)" is already replaced by ADR-317; this ADR keeps 15 minutes for a block and a stop.
- **ADR-315**: the ring and its eviction rule are unchanged; its size now sets the cap.
- **ADR-302**: collection, consent and the PSRAM gate are unchanged.
- **ADR-300 and ADR-330**: a burst must not starve REST or the WiFi supervisor; the heap gate and the yield between records are part of the decision.

## References

- `src/OTGW-firmware/RemoteTelemetryPolicy.h:21-51`, `RemoteTelemetryDevice.h:227`, `:1161`, `:1228-1290`, `:1316`, `:1692`, `:1699-1716`, `:1737`, `:2017-2026`, `:2029-2100` (origin/dev 8b976ac65).
- `tools/remote-telemetry/pocketbase/pb_migrations/1763100000_otgw_recorder.js:78-86`, `tools/remote-telemetry/pocketbase/README.md:185`.
- Field data (local files): `OTGW-field-data/remote-telemetry/daily_2026-12-17/INDEX.md`, `daily_2026-12-11/INDEX.md:35`, `daily_2026-12-12/INDEX.md:41`.
- Implementation task: TASK-3516 (created with this ADR; implementation starts only after Robert accepts the ADR).
