---
id: "ADR-358"
title: "OT-Direct discovery mode probes the boiler's Data-IDs in thermostat slots, remembers the answers and polls what the thermostat never asks"
status: "Proposed"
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

Proposed, 2026-12-18.

## Status History

```yaml
status_history:
  - date: 2026-12-18
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal (coordinator order 2026-12-18, relaying Robert; Proposed, not accepted)
    changed_via: adr-kit
```

## Context

Terms: OT (OpenTherm), ID (identifier), ACK (acknowledge), PIC (the microcontroller of the classic gateway), SAT (the smart autotune thermostat), MQTT (message queue telemetry transport), REST (representational state transfer web interface), UI (user interface), HA (Home Assistant), RAM (random access memory), AC (acceptance criterion), JSON (JavaScript object notation), TASK (the prefix of a backlog task id), ADR (architecture decision record), MWT (master wait time), OTGW (OpenTherm Gateway), RMT (remote control transceiver, the ESP32 peripheral).

On the OTGW32 (OT-Direct, no PIC) the firmware can run in master mode, where it is the only master and asks the boiler for the Data-IDs in a schedule. A tester sees that in master mode every ID is asked and so it becomes clear which ones the boiler supports; in gateway mode the same boiler shows empty cells for IDs the thermostat never asks (TASK-3560: IDs 18 and 26 on a Nefit boiler). Robert, interactive in the command line session on 2026-12-18 between about 08:46 and 08:47, relayed by the coordinator, verbatim: "Kan je zo'n Discovery Mode in de OTGW32 inbouwen? Om erachter te komen welke berichten ondersteund worden. En dit dan automatisch in vrije slots runnen. En dat dan onthouden en een lijst opbouwen van alle ondersteunde berichten. Berichten die dan niet door de thermostaat opgevraagd worden, kunnen dan door de firmware opgevraagd worden." And: "Deze specifieke Discovery Mode zou dus echt iets zijn voor de OTGW 32 en niet in de OTGW Classic voorkomen." After the first design he added (interactive, 09:00 the same day, relayed by the coordinator, verbatim): "Dat vind ik een goed idee. Een soort learning mode van 30 minuten voordat je zelf message ID's gaat opvragen. En dat dan alleen in de gateway mode van de OTGW 32." His four earlier answers of 08:35 on TASK-3560 stand: opt-in with an own ID list, only in a free slot with a fall-back, one probe per ID and then only if supported, release 2.0.0.

Facts at origin/dev a33130819 (read, not run; file names under `src/OTGW-firmware/`):

- Master mode: a schedule of 105 entries (`OTDirect.ino:217-225`, table `:231-357`, `OT_SCHEDULE_SIZE` `:362`), picked on a 100 ms timer by `scheduleMasterRequest()` (`:2362-2464`): the command ring first, ID 0 first when due, then round-robin; one frame per call. Learning: `otdNoteBoilerAnswer()` (`:2143-2167`) counts an Unknown-DataID answer as a strike and disables the entry at 3 strikes; the mandatory IDs 0, 1, 3, 14, 17 and 25 are never disabled (`:2139-2141`). The disabled flag and the strikes live in RAM only and reset on a mode switch, on the mode reset command and on reboot (`resetTransientState()` `:3477`); only the manual list (`UI=`) is persisted.
- A persisted list already exists: `processOT()` fills bitmaps of boiler read-acked, write-acked and unsupported IDs from every genuine boiler frame (`OTGW-Core.ino:6288-6337`); one Unknown-DataID answer sets the unsupported bit at once; a later genuine ACK clears it; they are saved to `/ot-boiler.json` on change with a 15 minute flush (`OTGW-Core.ino:8037-8054`) and loaded at boot. A Data-Invalid answer changes none of the bitmaps; it is only recorded as the latest answer type per ID in RAM (`recordBoilerAnswer()` `:6043`, 5 bytes per ID, not persisted). "Never asked", "asked, Data-Invalid" and "asked, no answer" are therefore the same state in the file: both bits clear. A frame the gateway made itself (`A` frames, loopback `B` frames, a replayed line) is not evidence (`OTDirect.ino:1206-1236`, `OTGW-Core.ino:6288`); a genuine `B` answer from the boiler to a request the gateway sent does count. OT-Direct reads the unsupported bitmap for ID 28 only (`OTDirect.ino:2648`); the schedule is not seeded from the file at boot.
- Gateway mode with a thermostat: the gateway sends nothing of its own between thermostat frames (`OTDirect.ino:2370`, TASK-1707). It uses a thermostat slot in two cases: the alternative slot for a thermostat ID known to be unsupported (`:2534-2578`; never mandatory IDs, never 9 and 100) and the ADR-224 slot for ID 28 (`:2645-2682`): a thermostat read that is eligible and has a cached answer younger than 30 s is answered from the cache, and the gateway's own read goes to the boiler in that slot. A free slot there means: a thermostat frame is pending, the master is idle, the cached answer is fresh. Nothing checks that the previous boiler answer reached the thermostat beyond the reply service (hold of at most 750 ms). The candidate list of the ID 28 slot excludes IDs 0, 28, 9, 100 and the manual lists, but not 17 or 25.
- Runtime gate: the combo image holds both engines (`libraries/Platform/src/boards.h:248-258`, `HAS_RUNTIME_HW_DETECT`); `isOTDirectEnabled()` (`OTGW-firmware.h:739-742`) is true only when the hardware mode is OT-Direct.
- Exposure: values decoded from a boiler answer flow through `bridgeFrameToParser()` into the normal decode, so MQTT, REST (`restAPI.ino:933-1019`) and the OT support grid get them; Home Assistant entities are published just in time when a valid value decodes (`OTGW-Core.ino:6362-6364`).

OpenTherm specification v4.2 (`docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md`): a read-data request is answered with read-ack, Data-Invalid (the ID is recognised, the data is not available now) or Unknown-DataID (the slave does not recognise the ID) (`:1204-1221`); a gateway has to forward within 7 ms and answer the master within 7 ms (`:1129`, `:1136`) and should try not to disturb the normal operation between room unit and boiler; if the boiler answers fast, an additional command before the room unit's command is possible (`:1121-1123`); slave answering time 20 to 400 ms, master wait time at least 100 ms, master communication interval at most 1.15 s (`:1112-1116`).

What is not known (stated so that nobody decides on a guess): how a real thermostat reacts when its read is answered from the cache while the gateway uses the slot; how often a real thermostat reads IDs other than 0 (needs a passive frame-rate capture of a real OTGW32 gateway session); how a real boiler behaves when it answers Unknown-DataID slowly or not at all; the effect of an extra frame on a thermostat's own timeout; the real flash wear beyond "write on change, 15 minute flush"; and that all of this timing is under investigation (TASK-3534.1, TASK-3535, TASK-3516, TASK-3522).

## Decision

Proposal (Proposed, not accepted; Robert accepts later, with a second reader; no code before that and before the spike): add a Discovery Mode to OT-Direct, in the gateway mode of the OTGW32 only, that first listens passively for 30 minutes, then finds out which Data-IDs the boiler supports, remembers it, and asks the supported IDs the thermostat never asks.

1. Gate: the code runs only when `isOTDirectEnabled()` is true (runtime hardware mode OT-Direct) and the OT-Direct mode is gateway mode; master mode keeps its existing schedule and learning. No `#ifdef` on the chip, and no symbol of it is reachable on a PIC boot. The Classic never sees it.
2. Learning phase (Robert, 09:00): before the firmware sends any own Data-ID request for discovery, it listens for 30 minutes and sends nothing of its own for discovery. It records which IDs the thermostat reads and writes, how the boiler answers each (ack, Unknown-DataID, Data-Invalid) and how often the thermostat reads each ID. The probing of step 4 starts only after it, and the recorded donor rate sets the probe gap; if no donor read was seen in the 30 minutes, the status says so and nothing is probed. The 30 minutes are a constant stated here, not a setting. Counting rule (proposal): minutes count only while the bus is online, a thermostat is connected and the mode is gateway; the counter pauses otherwise and does not reset, and resets to zero on a reboot. Once done, a flag and the thermostat read bitmap are persisted, so a later boot does not learn again; the reset command (step 6) clears it. When the setting is switched on later, the count starts then, from zero, unless the done flag is set. The status is visible in REST and the UI as state (off, learning, probing, done) with minutes counted of 30 and the number of probes sent and IDs found; no MQTT topic. The ADR-224 read of ID 28 for SAT is existing behaviour and is not a discovery request; the discovery sent-frame counter is separate.
3. Switch: a new boolean setting `settings.otd.bDiscovery` (JSON key `OTDdiscovery`), default off. The manual commands that mark IDs as unsupported, force a poll or clear the strikes stay, and the manual unsupported list (`UI=`) wins over discovery.
4. Slot rule: the donor slot of ADR-224. A donor is a thermostat read of a non-mandatory ID with a cached answer younger than a limit set in the spike; the gateway answers the thermostat from the cache and uses the slot for one probe. At most one probe per donor slot, a global minimum gap between probes (proposal 5 s, to be measured), never the mandatory IDs 0, 1, 3, 14, 17 and 25 and never 9 and 100 as probe, and 17 and 25 are removed from the donor list for discovery. A request after a completed exchange, outside a donor slot, is a later phase and only after the timing tasks show how much a thermostat frame may be delayed.
5. Verdicts, one probe per ID: an Unknown-DataID answer is definitive "not supported" (the specification says the slave does not recognise the ID) and is remembered; a Data-Invalid answer is "supported, no value now": it is never remembered as unsupported and the ID is asked again once per boot at most; a timeout or a corrupt frame is no verdict and does not count as a probe; stop on a boiler timeout, on a thermostat fault or on a thermostat frame that arrives during the probe. A genuine ACK still retracts an unsupported verdict, as today.
6. The list: reuse the bitmaps and `/ot-boiler.json` (acked and unsupported). The spike decides whether "probed, Data-Invalid" needs one more 32 byte bitmap in the same file under the same versioned header; if so it is the only new state. Write only on change, with the existing 15 minute flush; a reset command clears the discovery state including the learning done flag (name decided in the ADR review).
7. Use of the list: at boot the schedule is seeded from the file (entries with an unsupported bit start disabled, others stay), and in gateway mode the supported IDs the thermostat has not asked for some time are polled in donor slots with the tiers of the master schedule (10 s and 60 s), capped by the global gap; the spike states the lowest useful interval.
8. Exposure: no new surface. Values arrive through the normal decode; MQTT, REST, the support grid and the just in time Home Assistant entities follow from valid values; an unsupported or probed-without-value ID creates no topic and no entity.

## Decision Contract

### Must

- Discovery runs only when `isOTDirectEnabled()` is true, the mode is gateway mode and `settings.otd.bDiscovery` is on; with it off there is zero extra frame compared with today.
- No discovery request is sent before the learning phase has counted 30 minutes of bus online, thermostat connected and gateway mode; the discovery sent-frame counter stays 0 until then.
- At most one probe per donor slot and never a mandatory ID (0, 1, 3, 14, 17, 25), 9 or 100; a thermostat write is never the donor.
- A probe answer from the boiler counts as evidence in the existing bitmaps only as a genuine boiler frame (not `bLocalAnswer`, not `bReplayed`); the spike proves this on a probe the gateway sent.
- Data-Invalid and timeout never set the unsupported bit.
- The persisted state is written on change with the existing flush; no new file unless the spike shows the existing one cannot hold it.
- All state is changed on the loop task (ADR-242); no `String` in the hot path, no ArduinoJson; string literals in flash.

### Must Not

- Run on a PIC boot or the Classic, or change the PIC path.
- Delay or drop a thermostat frame: the forwarded frame stays within the 7 ms rule.
- Probe while SAT has a control write pending or while SAT has no fresh ID 25 (the donor rule of ADR-224 stays, extended; the spike names the exact guard).
- Ship before the spike has measured the frame counts.

### Exceptions

- None.

### Verification

- Host test of the learning phase and the slot and probe state machine: no discovery request before minute 30 and one only after (red on a rule that probes at minute 29, while the bus is offline or in master mode), and red first on a rule that probes a mandatory ID, probes twice in one donor slot, marks Data-Invalid unsupported, runs on a PIC boot or keeps probing after a boiler timeout; green on the rule. A host test that re-implements the code proves only the decision rule; the timing is proven on the bench.
- Passive bench on .76 with the real thermostat setup for 30 minutes (bench-tester): the discovery sent-frame counter stays 0, and the frame counts per ID, the boiler answer types and the thermostat read rate are captured; this also answers the open question about the real read rate.
- Bench with a thermostat simulator and a boiler simulator (bench-tester): frame counts per side before and after (0 thermostat frames lost or retried), the delay of forwarded frames measured with the TASK-3522 histogram or a logic analyzer, a 60 minute run, flash writes counted; falsified if any thermostat frame is lost or a forwarded frame exceeds 7 ms.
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
- A thermostat that does not like a cached answer is a risk we cannot rule out without a bench with a real thermostat.
- One more setting and one more reset command to document and test; a possible extra 32 byte bitmap and file version.
- Timing under investigation: the design waits for the spike and the timing tasks.

## Open Questions

- [ ] Does a real thermostat tolerate a read answered from the cache while the gateway uses the slot? The 30 minute learning phase gives the real read rate; tolerance still needs the bench.
- [ ] Learning phase details (recommendations in Decision step 2, each open for Robert): counting rule (recommended: bus online and thermostat connected; alternative: wall clock, which can finish with no data), once persisted against after every boot (recommended: once persisted; alternative: every boot, which delays probing after each reboot), pause against restart on a mode change or an offline bus (recommended: pause, reset only on reboot), constant against setting (recommended: constant).
- [ ] Is a "probed, Data-Invalid" bit needed in the file, or is the per-boot RAM record enough?
- [ ] Probe order: schedule order, slow tier first, or IDs seen in the thermostat's own reads first?
- [ ] Global minimum gap, donor cache age limit and lowest polling interval (proposals only, to be measured).
- [ ] Name and form of the reset command.
- [ ] IDs outside the 105 schedule entries (for example 10 to 13): in scope or not?
- [ ] Does a genuine boiler answer to a gateway-sent request reach the bitmaps in gateway mode in every case (the `A` and `B` tagging at `OTDirect.ino:1206-1236`)? The spike traces it.
- [ ] Release: 2.0.0 per Robert's pick of 08:35; acceptance is his, later.

## Related Decisions

- **ADR-224**: the donor slot for ID 28; this ADR generalises the pattern to discovery probes and removes IDs 17 and 25 as donors for it.
- **ADR-241**: master mode relay; master mode stays the source of the first list.
- **ADR-142 (Rejected)**: marking unsupported entities unavailable in Home Assistant; this ADR creates no entity for an unsupported ID instead.
- **ADR-242**: one writer for OT-Direct state.
- **ADR-355 and ADR-354**: timing work (RMT frames, own OT task) that changes how much slot time exists; independent, but the spike reads the same TASK-3522 histogram.

## References

- `src/OTGW-firmware/OTDirect.ino` (lines in Context), `OTGW-Core.ino:6288-6337`, `:8037-8054`, `OTGW-firmware.h:739-742`, `libraries/Platform/src/boards.h:248-258`.
- OpenTherm specification v4.2 in `docs/opentherm specification/`, lines 1112 to 1136 and 1204 to 1221.
- Tasks: TASK-3560 (this feature, retitled), TASK-3534.1, TASK-3535, TASK-3516, TASK-3522.
- Review status (2026-12-18): author read plus a second reader of the code facts (read-only schedule, slot and exposure facts, opened in the files); not a full independent read of this ADR. A full independent read happens before Robert accepts.
