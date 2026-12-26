---
id: "ADR-419"
title: "No wait of the remote telemetry upload is longer than 10 minutes (amends ADR-353 and ADR-317)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-315"
  - "ADR-317"
  - "ADR-353"
  - "ADR-418"
topics:
  - "remote-telemetry"
  - "upload"
  - "backoff"
aliases:
  - "maximum wait of the telemetry upload"
  - "ten minutes at most"
  - "retry wait of remote telemetry"
components:
  - "Remote telemetry uploader"
symbols:
  - "remoteTelemetryBackoff"
  - "remoteTelemetryBlocked"
  - "backoffMs"
  - "capFor"
  - "REMOTE_TELEMETRY_REFRESH_MS"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-419 No wait of the remote telemetry upload is longer than 10 minutes (amends ADR-353 and ADR-317)

## Status

Accepted, 2026-12-26.

## Status History

```yaml
status_history:
  - date: 2026-12-26
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-26
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, typed in the coordinator session on 2026-12-26 12:47: 'Accept ADR 419. En taak 3895 klopt met 10min.' (and task 3895 is right with 10 minutes)"
    changed_via: adr-kit lifecycle
```

## Context

After a failed upload of remote telemetry a gateway waits before it tries again, and each wait is longer than the one before. ADR-353 sets the maximum. When the collection point does not answer, that is half the time that fits in the buffer of the gateway, between 15 minutes and 4 hours. In all other cases it is 15 minutes. After a long failure it can take hours before the data flows again.

Robert accepted those limits on 2026-12-17. On 2026-12-26 Robert replaced them, typed in the coordinator session:

- 12:14, about a refused record: "Maximale wachttijd is 10min. Anders kan het teveel oplopen." (The maximum wait is 10 minutes. Otherwise it can grow too much.)
- 12:22, on the question whether that also holds when the server does not answer: "Ja Max 10min." (Yes, max 10 minutes.) The coordinator had said that this turns back the decision of 2026-12-17.
- 12:39: "Taak 3895 MOET mee met RC3." (Task 3895 MUST go into release candidate 3.)

**Robert's question was about a server that does not answer.** That the maximum holds for every wait of the upload is how the coordinator reads it. The table below names each case, so that Robert can see it.

Line numbers are at origin/dev, in `src/OTGW-firmware/`.

## Decision

No wait of the remote telemetry upload is longer than 10 minutes, whatever the reason, and the random part never goes above that.

**Decision Maker:** Robert van den Breemen, 2026-12-26 12:14 and 12:22, for the maximum when the server does not answer or refuses a record, and 12:47 for this record as a whole: "Accept ADR 419. En taak 3895 klopt met 10min." The other cases were first the reading of Agent: Claude (The Boss), and the regular check of 10 minutes (rule 3) a proposal of Agent: Claude (otgw-architect).

1. **The steps.** The wait after a failed attempt is 1, 2, 4, 8 and then 10 minutes. The real wait is a random part of that, from 50 to 100 %, as today. So after a longer failure a gateway tries again every 5 to 10 minutes, which is 6 to 12 times an hour.
2. **The same maximum for every reason.**

   | Case | Maximum until now | Maximum from now on |
   |---|---|---|
   | No answer, time-out, 404, 429, other 5xx | half the buffer time, 15 minutes to 4 hours | 10 minutes |
   | Login or token refused (401, 403) | 15 minutes | 10 minutes |
   | The telemetry ID exists on the server with another secret (409) | 15 minutes | 10 minutes |
   | Blocked by the maintainer (403 "otgw-blocked") | 15 minutes | 10 minutes |
   | The server pauses all uploads (503 "otgw-...") | 15 minutes | 10 minutes |
   | Stopped by the maintainer (the field `stopped`) | seen at the regular check, every 15 minutes | seen at the regular check, every 10 minutes |
   | A refused record (400) | 5 to 6 and 9 to 10 minutes (ADR-418) | the same |
   | Too little free memory for a connection | 30 seconds | the same |
   | Own network down | no wait, at once when it is back | the same |

3. **The regular check goes from 15 to 10 minutes** (`REMOTE_TELEMETRY_REFRESH_MS`). It is not a wait after a failure, but a stopped gateway learns only there that it may go on. `poll_minutes` in the health data follows by itself, and is then right for a paused and a blocked gateway too.
4. **The calculation per buffer goes away.** One fixed maximum needs no measured rate. The code that measures how fast the buffer fills, and only served this, is removed.
5. **`Retry-After` is not read.** Rule 9 of ADR-353 was never built. With a maximum of 10 minutes it adds little, so it lapses. A server that asks for a longer pause gets a new attempt after at most 10 minutes.

## Decision Contract

### Must

- Keep the random part and the generator per gateway (ADR-353 rules 1 and 5).
- Go back to the first step only after a stored record (ADR-353 rule 3).
- Keep the limits on the speed of the catch-up (ADR-353 rules 7 and 8).
- Keep every unsent record as long as the buffer has room (ADR-315).

### Must Not

- Add the random part on top of the 10 minutes.
- Use another maximum for one reason without a new decision.
- Wait shorter than ADR-418 says after a refused record.

### Exceptions

- An attempt itself takes time: a connection can hang for 10 seconds or more. That comes on top of the wait.
- Without a network or a valid clock there is no attempt, however long that lasts.

### Verification

Guideline-level (ADR-080) until the host test exists. Host tests on the real functions, each red on the code before or on a named variant:

- For every row of the table and any number of failures the wait is never above 10 minutes, and it differs between gateways.
- A failure of 4 hours, then an answer: the next attempt comes within 10 minutes, and no record is given up because of the shorter waits.
- The simulation of ADR-353 with 100 gateways that come back together, with the new maximum: the number of requests and logins stays below the ceiling of ADR-353 rule 8.

On the bench: the time between the return of the collection point and the first stored record.

`tests/test_remote_telemetry_backoff_cap.py` tests the calculation that goes away. It changes with this decision, and so do the tests that name 15 minutes.

## Alternatives Considered

- **Leave ADR-353 as it is.** Rejected by Robert.
- **10 minutes only when the server does not answer.** Not chosen: the other cases would then wait longer than a server that is down, and two limits need more code than one.
- **Leave the regular check at 15 minutes.** Possible, and it saves two requests an hour per gateway. Not chosen: a stopped gateway would then still take up to 15 minutes to go on, and `poll_minutes` would be wrong for a paused or blocked one.
- **Keep the calculation per buffer below the 10 minutes.** Not chosen: on the busiest known household the buffer holds about 1.9 hours (calculated), so half of it is always far above 10 minutes.

## Consequences

**Benefits**

- After a failure the data flows again within about 10 minutes, not after hours.
- One rule, and less code and static memory (the amount is measured at the build).

**Trade-offs**

- In a long failure each gateway tries 6 to 12 times an hour. That costs a secure connection each time, and with it memory for a few seconds.
- All gateways come back within 10 minutes, no longer spread over hours. The collection point gets its catch-up in a shorter time. The simulation has to show that it can.
- The regular check costs two more requests an hour per gateway.

## Related Decisions

- **ADR-353**: amended. Rule 1: the maximum is 10 minutes and the calculation goes away. Rule 2: no different maximum per reason. Rule 9 lapses. Rules 3 to 8 stay, with the change that ADR-418 makes.
- **ADR-317**: amended. Part A: a paused or blocked gateway waits at most 10 minutes, not 15. Part B: a stopped gateway checks every 10 minutes, not 15.
- **ADR-418**: the waits after a refused record; they stay.
- **ADR-315**: the buffer and its rules stay.

## References

- `src/OTGW-firmware/RemoteTelemetryPolicy.h:25-88`: the steps, the maximum and the calculation per buffer.
- `src/OTGW-firmware/RemoteTelemetryDevice.h`: `:1046` (regular check), `:1369-1373`, `:1561` and `:2230-2235` (measured rate), `:1823-1841` (`remoteTelemetryBackoff()`), `:1863` (block).
