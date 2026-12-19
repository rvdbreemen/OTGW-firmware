---
id: "ADR-358"
title: "OT-Direct discovery mode probes the boiler's Data-IDs in thermostat slots, remembers the answers and polls what the thermostat never asks"
status: "Accepted"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-224"
  - "ADR-241"
  - "ADR-355"
topics:
  - "opentherm"
  - "discovery"
  - "supported-data-ids"
  - "master-slot"
aliases:
  - "Discovery Mode"
  - "probe Data-IDs"
  - "supported message ids"
components:
  - "OT-Direct discovery"
symbols:
  - "otdRetSlotTaken"
  - "boilerAckedRead"
  - "boilerUnsupportedRead"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-358 OT-Direct discovery mode probes the boiler's Data-IDs in thermostat slots, remembers the answers and polls what the thermostat never asks

## Status

Accepted, 2026-12-18.

## Status History

```yaml
status_history:
  - date: 2026-12-18
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal (coordinator order 2026-12-18, relaying Robert; Proposed, not accepted)
    changed_via: adr-kit
  - date: 2026-12-18
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 09:07 on 2026-12-18, verbatim: \"Accepteer ADR 358.\"; and interactive 09:15, option A for the no-donor limit, verbatim: \"A: accepteren, grens vastleggen (Aanbevolen)\"; relayed by the coordinator. Second reader: Opus reviewer 2026-12-18, two blockers handled (1 fixed in text, 2 option A)."
    changed_via: adr-kit lifecycle
```

## Context

Terms: OT (OpenTherm), ID (identifier), ACK (acknowledge), PIC (the microcontroller of the classic gateway), SAT (the smart autotune thermostat), MQTT (message queue telemetry transport), REST (representational state transfer web interface), UI (user interface), HA (Home Assistant), RAM (random access memory), AC (acceptance criterion), JSON (JavaScript object notation), TASK (the prefix of a backlog task id), ADR (architecture decision record), MWT (master wait time), OTGW (OpenTherm Gateway), RMT (remote control transceiver, the ESP32 peripheral).

On the OTGW32 (OT-Direct, no PIC) the firmware can run in master mode, where it is the only master and asks the boiler for the Data-IDs in a schedule. A tester sees that in master mode every ID is asked and so it becomes clear which ones the boiler supports; in gateway mode the same boiler shows empty cells for IDs the thermostat never asks (TASK-3560: IDs 18 and 26 on a Nefit boiler). Robert, interactive in the command line session on 2026-12-18 between about 08:46 and 08:47, relayed by the coordinator, verbatim: "Kan je zo'n Discovery Mode in de OTGW32 inbouwen? Om erachter te komen welke berichten ondersteund worden. En dit dan automatisch in vrije slots runnen. En dat dan onthouden en een lijst opbouwen van alle ondersteunde berichten. Berichten die dan niet door de thermostaat opgevraagd worden, kunnen dan door de firmware opgevraagd worden." And: "Deze specifieke Discovery Mode zou dus echt iets zijn voor de OTGW 32 en niet in de OTGW Classic voorkomen." After the first design he added (interactive, 09:00 the same day, relayed by the coordinator, verbatim): "Dat vind ik een goed idee. Een soort learning mode van 30 minuten voordat je zelf message ID's gaat opvragen. En dat dan alleen in de gateway mode van de OTGW 32." His four earlier answers of 08:35 on TASK-3560 stand: opt-in with an own ID list, only in a free slot with a fall-back, one probe per ID and then only if supported, release 2.0.0.

Facts at origin/dev a33130819 (read, not run; file names under `src/OTGW-firmware/`):

- Master mode: a schedule of 105 entries (`OTDirect.ino:217-225`, table `:231-357`, `OT_SCHEDULE_SIZE` `:362`), picked on a 100 ms timer by `scheduleMasterRequest()` (`:2362-2464`): the command ring first, ID 0 first when due, then round-robin; one frame per call. Learning: `otdNoteBoilerAnswer()` (`:2143-2167`) counts an Unknown-DataID answer as a strike and disables the entry at 3 strikes; the mandatory IDs 0, 1, 3, 14, 17 and 25 are never disabled (`:2139-2141`). The disabled flag and the strikes live in RAM only and reset on a mode switch, on the mode reset command and on reboot (`resetTransientState()` `:3477`); only the manual list (`UI=`) is persisted.
- A persisted list already exists: `processOT()` fills bitmaps of boiler read-acked, write-acked and unsupported IDs from every genuine boiler frame (`OTGW-Core.ino:6288-6337`); one Unknown-DataID answer sets the unsupported bit at once; a later genuine ACK clears it; they are saved to `/ot-boiler.json` on change with a 15 minute flush (writer `OTGW-Core.ino:8036-8053`, dirty-flag flush `saveOtSupportFilesIfDirty` `:8055-8072`) and loaded at boot. A Data-Invalid answer changes none of the bitmaps; it is only recorded as the latest answer type per ID in RAM (`recordBoilerAnswer()` `:6043`, 5 bytes per ID, not persisted). "Never asked", "asked, Data-Invalid" and "asked, no answer" are therefore the same state in the file: both bits clear. A frame the gateway made itself (`A` frames, loopback `B` frames, a replayed line) is not evidence (`OTDirect.ino:1206-1236`, `OTGW-Core.ino:6288`); a genuine `B` answer from the boiler to a request the gateway sent does count. OT-Direct reads the unsupported bitmap for ID 28 only (`OTDirect.ino:2648`); the schedule is not seeded from the file at boot.
- Gateway mode with a thermostat: the gateway sends nothing of its own between thermostat frames (`OTDirect.ino:2370`, TASK-1707). It uses a thermostat slot in two cases: the alternative slot for a thermostat ID known to be unsupported (`:2534-2578`; never mandatory IDs, never 9 and 100) and the ADR-224 slot for ID 28 (`:2645-2682`): a thermostat read that is eligible and has a cached answer younger than 30 s is answered from the cache, and the gateway's own read goes to the boiler in that slot. A free slot there means: a thermostat frame is pending, the master is idle, the cached answer is fresh. Nothing checks that the previous boiler answer reached the thermostat beyond the reply service (hold of at most 750 ms). The candidate list of the ID 28 slot excludes IDs 0, 28, 9, 100 and the manual lists, but not 17 or 25.
- Runtime gate: the combo image holds both engines (`libraries/Platform/src/boards.h:246-259`, `HAS_RUNTIME_HW_DETECT`); `isOTDirectEnabled()` (`OTGW-firmware.h:739-742`) is true only when the hardware mode is OT-Direct.
- Exposure: values decoded from a boiler answer flow through `bridgeFrameToParser()` into the normal decode, so MQTT, REST (`restAPI.ino:933-1019`) and the OT support grid get them; Home Assistant entities are published just in time when a valid value decodes (`OTGW-Core.ino:6362-6364`).

OpenTherm specification v4.2 (`docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md`): a read-data request is answered with read-ack, Data-Invalid (the ID is recognised, the data is not available now) or Unknown-DataID (the slave does not recognise the ID) (`:1204-1221`); a gateway has to forward within 7 ms and answer the master within 7 ms (`:1129`, `:1136`) and should try not to disturb the normal operation between room unit and boiler; if the boiler answers fast, an additional command before the room unit's command is possible (`:1121-1123`); slave answering time 20 to 400 ms, master wait time at least 100 ms, master communication interval at most 1.15 s (`:1112-1116`).

First tester capture (an OTGW32 in master mode, beta.642, counted by the communication officer, 32 samples per ID, relayed by the coordinator on 2026-12-18; local only, no raw data in this ADR): the boiler answers ID 26 (hot water temperature) and ID 17 (modulation) 32 of 32 times with a read-ack and the value 0.00, also while a tap ran and the flame was on (the flow temperature of ID 25 rose from 45 to 65), while ID 18 (pressure, 1.89 to 2.10) and IDs 25, 28 and 19 follow the water. So a read-ack is not proof that an ID carries data: a boiler can acknowledge an ID with a constant 0.0. This capture is master mode and says nothing yet about gateway mode.

What is not known (stated so that nobody decides on a guess): how a real thermostat reacts when its read is answered from the cache while the gateway uses the slot; how often a real thermostat reads IDs other than 0 (needs a passive frame-rate capture of a real OTGW32 gateway session); how a real boiler behaves when it answers Unknown-DataID slowly or not at all; the effect of an extra frame on a thermostat's own timeout; the real flash wear beyond "write on change, 15 minute flush"; and that all of this timing is under investigation (TASK-3534.1, TASK-3535, TASK-3516, TASK-3522).

## Decision

Decision record (Robert, interactive 09:07 on 2026-12-18, verbatim: "Accepteer ADR 358."; and interactive 09:15 on the no-donor question, his choice verbatim: "A: accepteren, grens vastleggen (Aanbevolen)"; both relayed by the coordinator): accepted with option A, the limit stated. Second reader: a fresh Opus reviewer on 2026-12-18 read the ADR against the code and the specification; its two blockers were handled (blocker 1, seeding disabled schedule entries from the persisted list would be a permanent latch: fixed in the text; blocker 2, no donor on a thermostat that reads only mandatory IDs: option A, the limit stated, option B recorded as a later measured phase). No code before the spike.

The decision: add a Discovery Mode to OT-Direct, in the gateway mode of the OTGW32 only, that first listens passively for 30 minutes, then finds out which Data-IDs the boiler supports, remembers it, and asks the supported IDs the thermostat never asks.

1. Gate: the code runs only when `isOTDirectEnabled()` is true (runtime hardware mode OT-Direct) and the OT-Direct mode is gateway mode; master mode keeps its existing schedule and learning. No `#ifdef` on the chip, and on a PIC boot the code is compiled in but never executed (the combo image links both engines). The Classic never sees it.
2. Learning phase (Robert, 09:00): before the firmware sends any own Data-ID request for discovery, it listens for 30 minutes and sends nothing of its own for discovery. It records which IDs the thermostat reads and writes, how the boiler answers each (ack, Unknown-DataID, Data-Invalid) and how often the thermostat reads each ID. The probing of step 4 starts only after it, and the recorded donor rate (RAM only) sets the probe gap; after a reboot with the done flag set there is no recorded rate, so a fixed default gap applies until a donor read rate is seen again; if no donor read was seen in the 30 minutes, the status says so and nothing is probed. The 30 minutes are a constant stated here, not a setting. Counting rule (proposal): minutes count only while the bus is online, a thermostat is connected and the mode is gateway; the counter pauses otherwise and does not reset, and resets to zero on a reboot. Once done, a done flag is persisted as one extra key in `/ot-boiler.json` (under the existing version, no version bump) next to the thermostat read bitmap that already exists (`thermostatSentRead`, `/ot-thermo.json` key `sr`, `OTGW-Core.ino:6268-6271`, `:7980`), so a later boot does not learn again; the reset command (step 7) clears it. When the setting is switched on later, the count starts then, from zero, unless the done flag is set. The status is visible in REST and the UI as state (off, learning, probing, done) with minutes counted of 30 and the number of probes sent and IDs found; no MQTT topic. The ADR-224 read of ID 28 for SAT is existing behaviour and is not a discovery request; the discovery sent-frame counter is separate.
3. Switch: a new boolean setting `settings.otd.bIdDiscovery` (JSON key `OTDiddiscovery`, named so that it is not read as the MQTT Home Assistant discovery settings), default off. The manual commands that mark IDs as unsupported, force a poll or clear the strikes stay, and the manual unsupported list (`UI=`) wins over discovery.
4. Slot rule: the donor slot of ADR-224. A donor is a thermostat read of a non-mandatory ID (so never 0, 1, 3, 14, 17 and 25, and never a write) with a cached answer younger than a limit set in the spike; the gateway answers the thermostat from the cache and uses the slot for one probe. As in ADR-224 there is one donor candidate at a time with one stamp, not a per-ID cache table (the 512 byte variant Robert rejected there). At most one probe per donor slot, a global minimum gap between probes (proposal 5 s, to be measured), and never the mandatory IDs and never 9 and 100 as probe. Limit, stated plainly: a thermostat that reads only mandatory IDs (the recorded example reads IDs 0, 1, 16, 17, 24 and 25, ADR-224) gives no donor, so on such a setup discovery finds nothing; the learning phase detects this and the status says "no donor" instead of probing. A request after a completed exchange, outside a donor slot, is a later phase and only after the timing tasks show how much a thermostat frame may be delayed.
5. Verdicts, one probe per ID: an Unknown-DataID answer is definitive "not supported" (the specification says the slave does not recognise the ID) and is remembered; a Data-Invalid answer is "supported, no value now": it is never remembered as unsupported and the ID is asked again once per boot at most; a timeout or a corrupt frame is no verdict and does not count as a probe, but three timeouts for the same ID in one boot end the probing of that ID for that boot, so a boiler that never answers it cannot be re-probed forever; stop on a boiler timeout, on a thermostat fault or on a thermostat frame that arrives during the probe. A genuine ACK still retracts an unsupported verdict, as today.
6. Meaning of "supported": in the persisted list "supported" means "acked" (a read-ack was seen), not "carries data". Polling presentation (proposal, open for Robert): an ID whose every sample so far was exactly 0.0 (at least N samples, N decided in the spike; a never-asked ID has no sample in the learning phase, so this starts in the polling phase) is polled at the slowest tier, and its value is shown with a "constant zero" mark in REST and the UI; no Home Assistant entity is created for it until a non-zero value was seen. Alternative: poll at the normal tier and only add the mark. A constant zero is never shown as a plain measurement.
7. The list: reuse the bitmaps and `/ot-boiler.json` (acked and unsupported). The spike decides whether "probed, Data-Invalid" needs one more 32 byte bitmap in the same file as one extra key under the existing file version (a new version number would make a downgraded build drop the whole file, `OTGW-Core.ino:8009`); with the done flag of step 2 these are the only new persisted state. Write only on change, with the existing 15 minute flush; a reset command clears the discovery state including the learning done flag (name decided in the ADR review).
8. Use of the list: with discovery on and in gateway mode only, an unsupported bit read from the file makes discovery skip the probe of that ID; it never disables a schedule entry (one Unknown-DataID sets the bit, a disabled entry is never sent, so it could never be retracted by an ack) and master mode keeps its existing 3-strike rule unchanged. In gateway mode the supported IDs the thermostat has not asked for some time are polled in donor slots with the tiers of the master schedule (10 s and 60 s), capped by the global gap; the spike states the lowest useful interval.
9. Exposure: the surface is the status object of step 2 and the constant-zero mark of step 6, and one gate in the just in time Home Assistant publisher (`OTGW-Core.ino:6362-6364` queues discovery for any valid value, including 0.0, so it gets a condition for a constant zero). Otherwise values arrive through the normal decode; MQTT, REST and the support grid follow from valid values; an unsupported or probed-without-value ID creates no topic and no entity.

## Decision Contract

### Must

- Discovery runs only when `isOTDirectEnabled()` is true, the mode is gateway mode and `settings.otd.bIdDiscovery` is on; with it off there is zero extra frame compared with today.
- No discovery request is sent before the learning phase has counted 30 minutes of bus online, thermostat connected and gateway mode; the discovery sent-frame counter stays 0 until then.
- At most one probe per donor slot and never a mandatory ID (0, 1, 3, 14, 17, 25), 9 or 100; a thermostat write is never the donor.
- A probe answer from the boiler counts as evidence in the existing bitmaps only as a genuine boiler frame (not `bLocalAnswer`, not `bReplayed`); the spike proves this on a probe the gateway sent.
- Data-Invalid and timeout never set the unsupported bit. A read-ack means "supported" only in the sense of "acked"; an ID that acks 0.0 forever is neither re-probed nor looped on, and a constant zero is never presented as a plain measurement.
- The persisted state is written on change with the existing flush; no new file unless the spike shows the existing one cannot hold it.
- All state is changed on the loop task (ADR-242); if ADR-354 moves the scheduler into its own task, the writer rule moves with it; no `String` in the hot path, no ArduinoJson; string literals in flash.

### Must Not

- Run on a PIC boot or the Classic, or change the PIC path.
- Delay or drop a thermostat frame: the forwarded frame stays within the 7 ms rule.
- While SAT is active: probe while SAT has a control write pending or while SAT has no fresh ID 25 (ADR-224 checks neither today, `OTDirect.ino:2645-2651`; the spike names the exact guard). With SAT off no SAT guard applies.
- Ship before the spike has measured the frame counts.

### Exceptions

- None.

### Verification

- Host test of the learning phase and the slot and probe state machine: no discovery request before minute 30 and one only after (red on a rule that probes at minute 29, while the bus is offline or in master mode), and red first on a rule that probes a mandatory ID, probes twice in one donor slot, marks Data-Invalid unsupported, runs on a PIC boot or keeps probing after a boiler timeout; green on the rule. A host test that re-implements the code proves only the decision rule; the timing is proven on the bench.
- Passive bench on .76 with the real thermostat setup for 30 minutes (bench-tester): the discovery sent-frame counter stays 0, and the frame counts per ID, the boiler answer types and the thermostat read rate are captured; this also answers the open question about the real read rate.
- Bench with a thermostat simulator and a boiler simulator (bench-tester): frame counts per side before and after (0 thermostat frames lost or retried), the delay of forwarded frames measured with the TASK-3522 histogram or a logic analyzer, a 60 minute run, flash writes counted; falsified if any thermostat frame is lost or a forwarded frame exceeds 7 ms.
- Host test of an ID that acks 0.0 forever (as the ID 26 and ID 17 of the first capture): the state machine marks it acked, does not probe it again, does not loop, polls it at the slowest tier and sets the constant-zero mark after N samples; a later non-zero value clears the mark.
- A real boiler that answers IDs 18 and 26 (tester capture, Nefit): the discovered list shows them and their values appear in gateway mode.

## Alternatives Considered

- **A. Master mode only (no gateway discovery).** Works today and needs no slot rule, but the user has no thermostat then, and the learning is lost at every reboot. Kept as the source of the first list, not as the whole answer.
- **B. A request after every completed thermostat exchange (Robert's wording of 08:35).** More probe opportunities and independent of what the thermostat reads, but the boiler may need up to 400 ms and a thermostat frame arriving meanwhile waits for it; not measured. A later phase after the timing tasks.
- **C. Probe when the bus is idle on a timer.** There is no idle bus with a thermostat that talks about once a second; rejected for the same delay risk.
- **D. A fixed list of IDs per boiler brand.** No discovery, wrong for a boiler we have not seen; the manual list already covers a user's own choice.
- **E. Do nothing.** The tester keeps empty cells for IDs the thermostat never asks; rejected by Robert's request.

## Consequences

**Positive:**

- The supported IDs of a boiler are found without a thermostat that asks for them, and kept across reboots; the existing list and exposure are reused, so little new state.
- Default off and OT-Direct only: no change for anyone who does not switch it on, and none for the Classic.

**Negative:**

- The donor slot gives few probe opportunities on a quiet thermostat: discovery may take hours (to be measured, not estimated).
- On a thermostat that reads only mandatory IDs (the recorded example reads IDs 0, 1, 16, 17, 24 and 25) there is no donor at all: discovery finds nothing there, exactly for the setups where the thermostat never asks the extra IDs. That is the point of the first open question below.
- A thermostat that does not like a cached answer is a risk we cannot rule out without a bench with a real thermostat.
- A boiler can ack an ID with a constant 0.0 (first capture: ID 26 and ID 17), so a discovered "supported" ID can still be useless; mitigated by the constant-zero mark and the slow tier, not by the verdict.
- One more setting and one more reset command to document and test; a done flag and possibly one extra 32 byte bitmap as extra keys in the existing file.
- Timing under investigation: the design waits for the spike and the timing tasks.

## Open Questions

- [x] No-donor setups (decision for Robert, found by the second reader): options (A) accept the limit, discovery works only when the thermostat reads non-mandatory IDs and the status says "no donor" (recommended for the first version: smallest change, no extra timing risk); (B) add the later phase of a request after a completed exchange for such setups, after TASK-3534.1, TASK-3535 and TASK-3516 have measured the delay a thermostat frame can take; (C) use the alternative slot of TASK-1707 as a second carrier, which only exists when the thermostat asks an ID the boiler does not know. A is the recommendation; B is the real answer for Robert's goal and needs the measurements first. - **Answered 2026-12-18 by Agent: Claude (otgw-architect):** Option A. Robert, interactive 09:15 on 2026-12-18 (relayed by the coordinator), his choice verbatim: "A: accepteren, grens vastleggen (Aanbevolen)". The first version works only when the thermostat reads non-mandatory IDs and the status says no donor otherwise; option B (a request after a completed exchange) stays recorded as a later phase after TASK-3534.1, TASK-3535 and TASK-3516 have measured the delay.
- [x] Learning phase details (recommendations in Decision step 2, each open for Robert): counting rule (recommended: bus online and thermostat connected; alternative: wall clock, which can finish with no data), once persisted against after every boot (recommended: once persisted; alternative: every boot, which delays probing after each reboot), pause against restart on a mode change or an offline bus (recommended: pause, reset only on reboot), constant against setting (recommended: constant). - **Answered 2026-12-18 by Agent: Claude (otgw-architect):** Settled as written in Decision step 2 (counting only with bus online, thermostat connected and gateway mode; done flag persisted once; pause, no reset; constant of 30 minutes; REST object and UI line without MQTT topic). Coordinator reading 09:07 (his choices 1A, 2A, 3A, 4, 5, 6), accepted with the ADR by Robert (interactive 09:07 and 09:15).
- [x] Does a genuine boiler answer to a gateway-sent request reach the bitmaps in gateway mode in every case (the `A` and `B` tagging at `OTDirect.ino:1206-1236`)? The spike traces it. - **Answered 2026-12-18 by Agent: Claude (otgw-architect):** Yes, from the code (second reader): sendMasterRequestAsync bridges the request as an R frame (OTDirect.ino:2045-2047), which sets the read context in the bitmaps (OTGW-Core.ino:6256-6265), and the boiler answer is bridged as a genuine B frame, not local outside loopback (OTDirect.ino:1234, :2234); one exception: SAT simulation blocks TX (:2100).
- [x] Release: 2.0.0 per Robert's pick of 08:35; acceptance is his, later. - **Answered 2026-12-18 by Agent: Claude (otgw-architect):** Release 2.0.0 as Robert picked (interactive 08:35); the implementation starts only after the spike (see Spike Gates).

## Spike Gates

Accepted with a spike first. These items are the spike scope and the review points of the implementation task, not open questions of the decision; the implementation task starts only when the spike has answered them:

- Does a real thermostat tolerate a read answered from the cache while the gateway uses the slot? The 30 minute learning phase gives the real read rate; tolerance still needs the bench.
- Is a "probed, Data-Invalid" bit needed in the file, or is the per-boot RAM record enough?
- Presentation of an ID that acks a constant 0.0 (Decision step 6): recommended is the slowest poll tier plus a constant-zero mark after N samples and no Home Assistant entity until a non-zero value; alternatives: normal tier with only the mark, or show it as any value. The first capture was master mode: does a gateway-mode boiler behave the same (nothing known yet)?
- Probe order: schedule order, slow tier first, or IDs seen in the thermostat's own reads first?
- Global minimum gap, donor cache age limit and lowest polling interval (proposals only, to be measured).
- Name and form of the reset command.
- IDs outside the 105 schedule entries (for example 10 to 13): in scope or not?

## Related Decisions

- **ADR-224**: the donor slot for ID 28; this ADR generalises the pattern to discovery probes, with the same single donor candidate and a donor list without the mandatory IDs. The recorded thermostat that reads only mandatory IDs gives no donor.
- **ADR-241**: master mode relay; master mode stays the source of the first list.
- **ADR-142 (Rejected)**: marking unsupported entities unavailable in Home Assistant; this ADR creates no entity for an unsupported ID instead.
- **ADR-242**: one writer for OT-Direct state.
- **ADR-355 and ADR-354**: timing work (RMT frames, own OT task) that changes how much slot time exists; independent, but the spike reads the same TASK-3522 histogram.

## References

- `src/OTGW-firmware/OTDirect.ino` (lines in Context), `OTGW-Core.ino:6288-6337`, `:8036-8072`, `OTGW-firmware.h:739-742`, `libraries/Platform/src/boards.h:246-259`.
- OpenTherm specification v4.2 in `docs/opentherm specification/`, lines 1112 to 1136 and 1204 to 1221.
- Tasks: TASK-3560 (this feature, retitled), TASK-3534.1, TASK-3535, TASK-3516, TASK-3522.
- Review status (2026-12-18): author read plus a second reader of the code facts (read-only schedule, slot and exposure facts, opened in the files); not a full independent read of this ADR. A full independent read happens before Robert accepts.
