---
id: "ADR-418"
title: "A telemetry record is ticked off only on proof of storage, and is dropped only after three refusals with 5 and 10 minutes in between (amends ADR-315 and ADR-353)"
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
  - "ADR-353"
  - "ADR-417"
  - "ADR-419"
topics:
  - "remote-telemetry"
  - "recorder"
  - "upload"
aliases:
  - "proof of storage"
  - "refused telemetry record"
  - "third refusal"
components:
  - "Remote telemetry uploader"
symbols:
  - "remoteTelemetryOutcomeKeeps"
  - "remoteTelemetryUploadDone"
  - "remoteTelemetryReadStatus"
  - "remoteTelemetryUpload"
  - "classifyReply"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-418 A telemetry record is ticked off only on proof of storage, and is dropped only after three refusals with 5 and 10 minutes in between (amends ADR-315 and ADR-353)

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
    reason: "The coordinator read version 214306b9a on 2026-12-26, agreed with it and asked for the waits of 5 and 10 minutes that Robert set at 12:14. Accepted on Robert's advance approval, typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' (all ADRs you still want to put to me, I agree with in advance). The coordinator read the text on 2026-12-26; Robert did not read it"
    changed_via: adr-kit lifecycle
```

## Context

Terms: the ring, the one buffer in PSRAM (extra memory on some boards) that holds telemetry records until they are sent (ADR-315); seq, the rising number of a record; duplicate, the answer that the collection point already has this seq.

A record is ticked off when the upload goes on to the next one. Today that goes wrong in three cases:

1. **A 200 counts as stored without a look at the answer** (`RemoteTelemetryPolicy.h:131`). Only the id of the stored record in the answer shows that it was stored.
2. **Three refusals can follow each other within minutes.** The collection point refuses a record with a 400. After the third refusal the record is given up and counted as lost (ADR-315 decision 4, `RemoteTelemetryDevice.h:2151-2163`). The waits between them are the first steps of ADR-353, about one and two minutes. A short fault at the collection point can then cost records.
3. **A 400 from the login counts against the record that waits behind it**, although that record was not looked at.

Robert decided this on 2026-12-26, typed in the coordinator session:

- 11:15: "Dus alleen als een upload slaagt, dan mag je de upload afvinken. Dus moet je het robuust hernieuw proberen." (Only when an upload succeeds may you tick it off. So you have to retry robustly.)
- 11:53: "Onder voorwaarde dat die weigeringen voldoende in de tijd uit elkaar liggen." (On condition that those refusals are far enough apart in time.)
- 12:11: "Bij weigering moet je simpelweg pauzeren/backoff doen en dat mag oplopen. En dan doorgaan waar je was. Alleen als het drie keer geweigerd wordt skip je het probleem record." (On a refusal simply pause or back off, and that may grow. Then go on where you were. Only when it is refused three times do you skip the problem record.)

- 12:14: "Nee met skippen bedoel ik dat je het record laat vervallen en doorgaat met het volgende. Maximale wachttijd is 10min. Anders kan het teveel oplopen." (By skipping I mean that you drop the record and go on with the next one. The maximum wait is 10 minutes. Otherwise it can grow too much.)

The last two replace an earlier plan of the same day to keep refused records.

Line numbers are at origin/dev, in `src/OTGW-firmware/`.

## Decision

The upload ticks a record off only when the collection point proves that it has it; after a refusal the upload waits about 5 minutes, after a second one about 10, and a third refusal drops the record and counts it as lost.

**Decision Maker:** Robert van den Breemen, 2026-12-26 11:15, 11:53, 12:11 and 12:14, the maximum of 10 minutes included. The first wait of 5 minutes is the choice of Agent: Claude (The Boss).

1. **Proof.** A record is stored when the answer is a 200 that names the id of the stored record, or a duplicate. Nothing else is proof.
2. **Refused.** A 400 on the record itself that is no duplicate is a refusal. The upload stops for 5 to 6 minutes, and then offers the same record again. After a second refusal it stops for 9 to 10 minutes. The third refusal drops the record: it is counted as lost, and the upload goes on with the next one.
3. **Only refusals count.** An attempt without an answer in between does not count and does not clear the count. The count belongs to one seq.
4. **A 200 without an id is no proof and no refusal.** The record is kept and the upload waits as when the service does not answer. If the record was stored after all, the next attempt gets a duplicate.
5. **A 400 from a login is a failed login**, never a refusal of a record. The record is kept.

The exact wait between those limits is random, from the generator of ADR-353 rule 5, so that units do not come back at the same moment. Newer records wait in the ring in the meantime.

## Decision Contract

### Must

- Read an answer with a `Content-Length`, one that is `chunked`, and one that ends when the connection closes. Without that, the id can be missed and the upload would stand still.
- Decide on proof from the answer to the record itself, not from a later request on that connection.
- Keep counting a skipped record in `refused_lost` and in the next record, as today.
- Go on recording during the waits.

### Must Not

- Wait shorter than 5 minutes after the first refusal or 9 minutes after the second, or longer than 10 minutes after any refusal.
- Drop a record for any other reason than a third refusal or a full ring (ADR-315).
- Add a second place that holds records (ADR-315).

### Exceptions

- The user's Off and a new consent forget what was recorded (ADR-315 decision 7). That is no loss.

### Verification

Guideline-level (ADR-080) until the host tests exist. Host tests on the real code, each red on the code before or on a named variant:

- A collection point that refuses everything for 10 minutes and then accepts: every record is stored, none is skipped.
- One record that is always refused: offered three times, with 5 to 6 and 9 to 10 minutes in between, then dropped and counted once. The next record follows.
- Refused, no answer, refused, refused: skipped at the third refusal, not earlier or later.
- A 200 without an id, a chunked 200 with an id, a chunked duplicate, a 400 from the login: kept, stored, stored, kept.

## Alternatives Considered

- **Put a refused record on a list, let newer records go on, and offer it again later.** Proposed on 2026-12-26 by the architect and otgw-heap. Rejected by Robert in favour of the simple pause. It loses less, but needs a list, a second way to read the ring and more tests.
- **Never skip a refused record.** Not chosen: one record that the collection point can never take would stop all uploads.
- **Leave the waits as they are.** Not chosen: three refusals within minutes can all come from one short fault.

## Consequences

**Benefits**

- No record is ticked off that is not stored, except one that is refused three times, and that one is counted.
- A fault at the collection point of less than about 14 minutes that answers with 400 costs no records.
- Little code: the count and the skip exist already.

**Trade-offs**

- One bad record holds up the newer ones for 14 to 16 minutes. They wait in the ring, which covers about 1.9 hours on the busiest known household (calculated). About seven bad records in a row can fill it there, and then the oldest records are lost and counted.
- A fault with 400 on everything that lasts longer costs one record in every 14 to 16 minutes.

**What this does not solve**

- What is in memory at a restart or a power cut. Robert accepted that at 11:16.
- An answer such as 404 or 500 that comes back for one record only. That counts as a service that does not answer, so the upload waits and the record is kept. No case of it is known.
- Whether the collection point keeps the record after its 200, for example at a power cut of the server. Robert agreed at 12:11 to a small task for that.

## Related Decisions

- **ADR-315**: amended. Decision 4: a 200 releases a record only with an id, and the waits between the three refusals are 5 to 6 and 9 to 10 minutes. The skip at the third refusal stays, and so do the other decisions.
- **ADR-353**: amended. Rule 2, the row for a 400: the waits after the first and the second refusal are 5 to 6 and 9 to 10 minutes, not the steps of the ladder. This record changes no other wait.
- **ADR-417**: goes first. It makes sure that a record reaches the ring.

## References

- `src/OTGW-firmware/RemoteTelemetryDevice.h`: `remoteTelemetryReadStatus()`, `remoteTelemetryUpload()`, `remoteTelemetryLogin()`, `remoteTelemetryOutcomeKeeps()`, `remoteTelemetryUploadDone()`.
- `src/OTGW-firmware/RemoteTelemetryPolicy.h:128-150`: `classify()` and `classifyReply()`.
- RFC 9112, section 6.3, the length of an answer: <https://www.rfc-editor.org/rfc/rfc9112#section-6.3>.
