---
id: "ADR-440"
title: "OT-Direct skips string Data-IDs 93, 94 and 95 in its poll and discovery, and never exposes the serial number"
status: "Proposed"
date: "2027-01-02"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
format: "canonical"
topics:
  - "opentherm"
  - "ot-direct"
  - "string data-ids"
  - "brand name"
  - "privacy"
  - "home assistant discovery"
  - "discovery"
aliases:
  - "ID 93"
  - "ID 94"
  - "ID 95"
  - "Brand Index"
  - "Brand Version"
  - "Brand Serial Number"
  - "TASK-4069"
  - "TASK-4071"
  - "TASK-4072"
components:
  - "OT-Direct poll schedule"
  - "OT-Direct discovery probe"
  - "Home Assistant discovery"
symbols:
  - "R_ENTRY"
  - "scheduleMasterRequest"
  - "otdReadRequestData"
  - "otdPmOnAnswer"
  - "kRetiredSatEntities"
context_scope: "selective"
---

<!-- markdownlint-disable MD025 -->

# ADR-440 OT-Direct skips string Data-IDs 93, 94 and 95 in its poll and discovery, and never exposes the serial number

## Status

Proposed, 2027-01-02 (guideline-level until the host tests of TASK-4071 land; no CI gate of its own).

## Status History

```yaml
status_history:
  - date: 2027-01-02
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal on coordinator order (2027-01-02), after the TASK-4069 firmware question; revised the same day after review by Claude-dev and the coordinator (pairing of own requests, recorder masking, manual PM=95, one-shot split to TASK-4072; revised after the TASK-4071 review: local OT log exception for every 95 frame, retained value until the new text is complete, no 95 in the boiler cache, PIC-style T/B playback in the bench; second revision after Claude-dev's follow-up (TASK-4071 e57ef8374): boiler cache skips 93, 94 and 95 (master-mode cache read answers Data-Invalid), measured fair-turn shifts for 101 rows documented here so ADR-378 stays untouched; third revision after Claude-dev's code read (TASK-4071 9fcdf779d): raw port 25238 bridge as exception, raw otmessage named, PM= stop at HB-1 documented, refused position emptied, master-mode cache Unknown-DataID case, up to 432/day, pairing slot details; fourth revision after Robert's DM 1588960385300561994 (entry 743): the boot read of 93 and 94 at least once within 30 minutes after every reboot is mandatory, free turns only, TASK-4072 folded into TASK-4071; no free turn within 30 minutes is an open question to Robert (advice: no pre-emption))
    changed_via: adr-kit
```

## Context

Terms: OpenTherm (OT), Data-ID (the identifier in an OT frame), HB/LB (high byte and low byte of a frame's data word), OT-Direct (the master/relay OT engine of the OTGW32), PIC (the microcontroller of the classic gateway), HA (Home Assistant), SAT (the smart autotune thermostat in the firmware).

OpenTherm specification v4.2, paragraph 5.3.2 (`docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1737-1790`), defines three string Data-IDs: 93 (Brand Index), 94 (Brand Version), 95 (Brand Serial Number). Each frame carries one ASCII character: the READ-DATA request holds the character index in HB, and the READ-ACK holds the string length in HB and the character in LB. The specification is ambiguous about HB: the field is called "max-brand-index-number", but the worked example ("boiler", 6 letters) answers HB = 6. The table at `:1368-1384` calls 93 to 95 "Not mandatory"; paragraph 5.3.2 (`:1769`) calls them mandatory for the slave. A boiler may answer UNKNOWN-DATAID or DATA-INVALID. A full string costs one request per character (index 0 to 49), and the index exists only in the request, never in the answer.

Firmware facts at origin/dev d1c9ea433:

- The OT-Direct master poll table (used in master mode and, except in monitor mode, in gateway mode too: `OTDirect.ino:3816-3820`, recorded in ADR-179) contains `R_ENTRY(93/94/95, OT_SLOW_INTERVAL_MS)` with the comment "index-based; will get index 0 only" (`OTDirect.ino:816-819`; `OT_SLOW_INTERVAL_MS` = 600000 ms at `:612`). Every read entry sends data from `otdReadRequestData()`, which returns 0 for every ID except 70 (`:2963-2971`), so only index 0 is asked. Every 10 minutes the OTGW32 therefore sends three frames and receives only the length and the first character.
- Home Assistant discovery lists 93, 94 and 95 as six u8 entities (`brand_hb_u8`/`brand_lb_u8` and the version and serial counterparts; `MQTTHaDiscovery.cpp:1144-1152`, count table `:1702-1704`), including the serial number of ID 95, a device identifier that has no place in HA.
- ADR-358 (OT-Direct discovery) is not implemented yet (TASK-3560 is To Do; no `bIdDiscovery` code). Its model is one probe per Data-ID on the acked/unsupported bitmaps; applied to a string ID a single probe at index 0 receives READ-ACK and would mark the ID "supported" while returning only the length and the first character.
- TASK-4069 asks the dashboard to show brand and version as soon as the unit passes them (from thermostat frames; dashboard work in progress) and asks the firmware side whether the gateway may request 93 and 94 once after start; its AC3 says ID 95 is never shown.
- The PM= priority message already knows string IDs: `otdPmStringId()` and the chain in `otdPmOnAnswer()` (`OTDirect.ino:2778-2799`) walk index 0 to HB-1; PM= for an ID outside the table still goes through the command queue (`OTDirect.ino:5859-5887`). The chain stops at HB-1 and has no cap of 50.
- ID 95 is not filtered from the firmware's own outputs: the telemetry recorder and MQTT pass on decoded frames for 95 when a thermostat or a PM=95 request asks it. The recorder gives every captured OT frame a sequence number even when it cannot hold the frame, so a gap counts as a lost frame on the laptop (`RemoteTelemetryDevice.h:915 ff`); ID 95 must therefore be masked in place or skipped before numbering, never dropped after numbering.

## Decision

OT-Direct removes the string Data-IDs 93, 94 and 95 from its periodic poll table and from its discovery probe candidates, publishes no Home Assistant entities or other structured output for 95, and builds the brand name (93) and brand version (94) passively from the characters read on the bus, and after every boot reads 93 and 94 actively at least once and within 30 minutes after boot when the complete texts are not already present from passive frames (Robert, entry 743; never 95, free scheduler turns only).

## Decision Contract

### Must

- The OT-Direct schedule table contains no entry for 93, 94 or 95; the table size constant matches. A host test asserts none of the three is in `otSchedule`; a request log in master and gateway mode with the default configuration shows no own frame for 93, 94 or 95.
- Home Assistant discovery has no entity for 95 and none of the six `brand_*_hb_u8`/`brand_lb_u8` entities for 93/94/95. Because a broker keeps retained discovery configs, the six entities and their retained state topics are retired on the discovery pass like `kRetiredSatEntities` (`MQTTHaDiscovery.cpp:3953-4013`), so existing installations lose them; 95 is retired on both the entity and the value path. The retained MQTT text and the Home Assistant text sensors keep the last complete text; when the text restarts with another length the old retained value stays on the broker until the new text is complete (documented; no empty retained publish on restart).
- Passive build: a boiler READ-ACK for 93 or 94 is paired with the master request that carried the character index, whether that request was a thermostat read or the gateway's own request (R-frame, for example PM=93/94); a READ-ACK without its paired request is dropped and never fills a position (host test with a missing request frame). The request HB is the index, the answer HB is the length, the answer LB is the character. To cover the specification ambiguity, the character carried by a READ-ACK is accepted at the index of its paired request, including position HB when a boiler sends it, capped at 49; a refused position (DATA-INVALID or UNKNOWN-DATAID) is emptied: a refusal at position HB leaves the text intact, an earlier refusal makes the text incomplete. A changed HB restarts the string. One slot holds the last thermostat read (T) and one the last gateway request (R); an A frame ends the T slot; an answer counts within 1 s; if both slots fit the answer with different positions the character is dropped. The complete text is exposed as brand name (93) and brand version (94) through REST and MQTT for the dashboard and, in HA discovery, as two diagnostic text sensors (Boiler Brand, Boiler Brand Version) announced only when the complete text has arrived; the passive path sends no frame of its own.
- ID 95 is never exposed in automatic outputs: no schedule entry, no boot-read request, no HA entity, and no ID 95 character in any structured output: MQTT decoded topics and the raw `otmessage` topic, REST, the dashboard API, HA or the remote telemetry recorder. The recorder keeps its frame sequence intact: a 95 frame is masked in place (its data word cleared) or skipped before a sequence number is assigned, never dropped after numbering, so no gap appears on the laptop (`RemoteTelemetryDevice.h:915 ff`); debug lines that reach the recorder through the tee are filtered the same way. Passive thermostat-to-boiler frames are still passed through untouched (ADR-378's gateway rule); the firmware's own outputs never carry the serial number. A manual PM=95 typed by the local user keeps working; its answer appears only in the local OT log. The local OT log on the unit is an exception for every 95 frame on the bus, whether a thermostat asked it or a local user typed PM=95: it shows the raw frame lines (hex) and the character log line, and no masker is applied there. The boiler cache keeps none of 93, 94 and 95: the cache store skips 93, 94 and 95 (`OTDirect.ino` `otBoilerCacheStore()`; the cache holds one value per ID and cannot keep a character index, and a master-mode thermostat read of 93/94 answered from the cache got the last character on every position before this). A thermostat read of 93/94/95 answered from the master-mode cache gets Data-Invalid when the boiler has not answered Unknown-DataID for it, and Unknown-DataID when the boiler's last answer was Unknown-DataID (existing master-mode rule, `handleMasterModeSlaveFrame()`), never a stale character. The legacy port 25238 raw bridge (`otDirectBridgeWriteLine()` on OT-Direct and the PIC byte mirror on the Classic) passes every raw frame, including 95, because it is the transparent line for OTmonitor; it stays that way on both boards. The raw MQTT `otmessage` topic stays closed for 95.
- ADR-358's discovery probe (TASK-3560) excludes 93, 94 and 95 from the probe candidates and from the poll list seeded from the probe results: the probe decision rule never selects them and an own probe never marks them supported; its host test fails if any of 93, 94 or 95 is chosen.
- PM=93 and PM=94 keep working without a table entry through the command queue (`OTDirect.ino:5859-5887`) and build the brand text through the pairing above; `tests/test_otd_pm_chain_tsp.py` stays green and gains cases for 93/94; the chain's cap of 50 is fixed and its stopping point is documented: it asks positions 0 to HB-1 like the PIC, so a boiler whose HB is the highest position (literal reading of the specification) would answer the last character only at position HB, which PM= does not ask; the text would then be complete without that letter (for example "boile" for "boiler"). No such boiler has been seen; TASK-4071 keeps the PIC-compatible stop for PM=; the mandatory boot read asks up to position HB inclusive (Must, boot read). Manual PM=95 keeps working and logs only locally.
- Boot read (Robert, entry 743, DM 1588960385300561994): after every boot, ID 93 and 94 are read actively at least once and within 30 minutes after boot when the complete texts are not already present from passive frames (a text completed passively before the deadline counts as read; passive completion before or during the read stops it). The read starts in the first free scheduler turn after boot; master mode and gateway free slots only (the `otdAltSlotTaken` rule of TASK-1707; never pre-empts a thermostat frame), one frame per free turn below MsgID 0, 25 and SAT priority, never in monitor mode. It asks index 0, then 1 up to position HB inclusive (cap 49), stops at a data-invalid position, UNKNOWN-DATAID or timeout, retries until both texts are complete or the boiler refused, never asks 95, and does not repeat periodically afterwards. When 30 minutes pass without a free turn, the status shows not read yet and the read continues at the first free turn without pre-empting thermostat frames.

### Must Not

- No periodic request for 93, 94 or 95, from the schedule table or from the discovery-then-poll path; no second boot read in the same boot after both texts are complete or refused.
- No automatic request or publication of ID 95 in the firmware's own structured outputs (schedule, one-shot, HA, MQTT decoded topics and the raw `otmessage` topic, REST, dashboard API, remote telemetry recorder). Raw pass-through streams are the exception: the local OT log (raw frame lines and character log line) and the legacy port 25238 bridge (`otDirectBridgeWriteLine()` on OT-Direct, the PIC byte mirror on the Classic), on both boards, also for a manual PM=95; no masker is applied there.
- No string Data-ID in the ADR-358 probe candidate set; no own probe may mark 93, 94 or 95 as supported.
- Do not build a character into the text without its paired request frame; a missing or mismatched request drops the character.
- Do not drop an ID 95 frame after the recorder has assigned its sequence number; mask it or skip it before numbering.
- Do not pre-empt a thermostat frame in gateway mode: own boot-read requests use free turns and free slots only (ADR-378).
- No `String` class in hot paths, flat JSON, PIC commands only via `addCommandToQueue()`.

### Exceptions

- A manual PM=95 request typed by the local user keeps working as on the PIC. Raw pass-through streams are the exception for every 95 frame on the bus: the local OT log (raw frame lines in hex and the character log line) and the legacy port 25238 raw bridge for OTmonitor (`otDirectBridgeWriteLine()` on OT-Direct and the PIC byte mirror on the Classic), also when a thermostat reads 95; no masker is applied there. Structured outputs, the raw MQTT `otmessage` topic and the remote telemetry recorder never carry the serial number.

### Verification

Guideline-level (ADR-080): no CI gate of its own; the host tests of TASK-4071, a playback run and a field report are the check.

- Host tests: `otSchedule` has no 93/94/95; HA discovery table has no 95 and no brand u8 entities, and the retirement list holds the six entities and their state topics; passive text build from synthetic frames (out-of-order indices, a missing request frame drops its character, the gateway's own R-frame counts as paired request so PM=93 builds a name, changed HB restarts the string, a refused position is emptied (a refusal at position HB leaves the text intact, an earlier refusal makes it incomplete), position HB accepted, cap 49, a 95 frame produces no output and keeps the recorder sequence contiguous; the boiler cache holds none of 93, 94 and 95 and a master-mode cache read gets Data-Invalid or, when the boiler's last answer was Unknown-DataID, Unknown-DataID; the fair-turn longest times of ADR-378 were re-measured for 101 rows (`tests/test_otd_slow_sending_3774.py` thresholds follow, numbers under Related Decisions)); PM=93/94 path, PM=95 local-only and the refusal path in `tests/test_otd_pm_chain_tsp.py`. Boot read: red on reading after 30 minutes or never starting, probing 95, repeating after complete, pre-empting a thermostat slot or running in monitor mode; green on the read starting in the first free turn and completing within 30 minutes, passive completion before or during the read stopping it, stop at data-invalid, UNKNOWN-DATAID or timeout, retry after a timeout, and the not-read-yet status with retry at the first free turn when no turn appears before the deadline.
- Playback and bench: loopback cannot exercise 93/94 (`otLoopbackData[]` at `OTDirect.ino:2319`, 0xFFFF for those IDs; the PM chain is not run in the loopback reply path around `:2645`); the passive build is tested with a playback file `/otgw_simulation.log` (request 93 index 0, 1, 2 followed by answers with length and character); a request log on an OTGW32 shows the own boot read of 93 and 94 within 30 minutes after boot and no own 95 frame (master mode and a gateway with a quiet slot); the bench playback also includes a PIC-style T/B log (no A or R frames in between) for the passive build on the Classic path.
- Field: a tester with a real boiler that supports 93 reports whether the boiler answers 93/94, whether the boot read causes refusals or bus-load complaints and whether the 30-minute deadline is met in the field.
- `python scripts/adr_governance.py lint` and `index-check` stay clean.

## Alternatives Considered

- **Alternative A: keep the index-0 slow poll and show HB/LB (current).** Rejected: three frames per 10 minutes per unit yield only the length and the first character, published as misleading numeric u8 entities; it also publishes the ID 95 serial number and its length.
- **Alternative B: read the full strings periodically in the schedule.** Rejected: up to 50 frames per string per cycle (100 for 93 and 94), which conflicts with ADR-378's one frame per second in fair turns and with the gateway slot rules of ADR-179; the bus load is not acceptable for a brand string.
- **Alternative C: treat 93, 94 and 95 as ordinary Data-IDs in the ADR-358 discovery probe.** Rejected: the one-probe-per-ID model gets READ-ACK at index 0 and marks the ID supported while returning only the length and first character, and the seeded poll list would then poll them; it does not read the text and burns donor slots.
- **Alternative D: passive build only, no active read at all.** Rejected by Robert's decision (entry 743): passive only leaves brand and version unread when the thermostat does not ask 93/94; the mandatory boot read within 30 minutes replaces it.
- **Alternative E: one-shot read of 93, 94 and 95.** Rejected: the serial number identifies the device and has no user-facing purpose (TASK-4069 AC3); 95 is never requested automatically or exposed.
- **Alternative F: refuse PM=95 entirely.** Rejected on coordinator decision (2027-01-02): PM= is a local diagnostic command; it keeps working for the local user and its answer stays in the local log only.

## Consequences

**Positive:**

- Removes up to three own frames per 10 minutes per unit (up to 432/day in master or gateway mode, only while the boiler answers these IDs; after three Unknown-DataID answers a row leaves the table, and in gateway mode the rows only go out in free slots) that returned only the length and the first character.
- Removes six misleading HA u8 entities and stops publishing the ID 95 serial number and its length in HA, MQTT, REST, dashboard API and remote telemetry.
- Keeps ADR-358's one-probe-per-ID discovery model clean and costs no bus traffic for passive collection (one boot read within 30 minutes when no passive text arrived).
- Reuses an established pattern for removing published entities (`kRetiredSatEntities`).

**Negative:**

- The boot read costs up to 50 frames per string once (max 100 for both, typically 10 to 30), retries until complete or refused, and stops for the rest of the boot after UNKNOWN-DATAID; on units whose thermostat never reads 93/94 the brand and version depend on this read.
- In gateway mode with a thermostat that leaves no free slot, the boot read cannot run; the status shows not read yet beyond the 30-minute deadline and the read runs at the first free turn (open question to Robert whether pre-emption is allowed; advice: no).
- The six removed HA entities disappear from existing installations (retained configs cleared); automations using them stop working and must move to the brand/version text or the maker code.
- Removing three rows changes the fair-turn order slightly (104 to 101 rows in use): the measured longest times move as listed under Related Decisions (ADR-378); the scheduler host tests keep passing with thresholds updated for the new table and ADR-378's Accepted table stays untouched.
- The PM chain asks positions 0 to HB-1 like the PIC; a boiler whose HB is the highest position (literal reading of the specification) would answer the last character only at position HB, which PM= does not ask, so PM=93/94 would build the text without that letter (for example "boile" for "boiler"); no such boiler has been seen, TASK-4071 keeps the PIC-compatible stop for PM= and the mandatory boot read asks up to position HB inclusive.
- A refused position is emptied: a refusal at position HB leaves the text intact, an earlier refusal makes it incomplete (the text is never shown with a hole).
- Passive accumulation needs both frames: on a path or capture that drops the request, the character is lost by design. A 95 frame still travels on the OpenTherm wire between thermostat and boiler and in raw bus captures outside the gateway; the gateway itself neither stores nor publishes it in its structured outputs; the raw pass-through streams (the local OT log and the legacy port 25238 bridge, on both boards) show it as described under Must and Exceptions. The retained MQTT text and HA text sensor keep the last complete text; when the text restarts with another length the old value stays on the broker until the new text is complete.

**Risks and mitigations:**

- *Risk*: the boot read disturbs SAT or thermostat timing. *Mitigation*: free scheduler turns only, below MsgID 0, 25 and SAT priority, one frame per turn, never in monitor mode, stops on the first refusal or timeout.
- *Risk*: no free turn within 30 minutes on a busy gateway misses the deadline. *Mitigation*: start in the first free turn, the status shows not read yet, retry at the first free turn; pre-emption of a thermostat frame is an open question to Robert (advice: no).
- *Risk*: the specification ambiguity on HB mixes characters or drops the last one. *Mitigation*: accept the character at the paired request's index including position HB, cap 49, a refused position is emptied (a refusal at position HB keeps the text, an earlier refusal makes it incomplete); host tests cover both readings.
- *Risk*: a retained broker config keeps showing the serial number after the code stops publishing it. *Mitigation*: the retirement list clears the discovery configs and state topics on the discovery pass; a host test asserts the list.
- *Risk*: masking or skipping a 95 frame breaks the recorder sequence count. *Mitigation*: mask in place or skip before the sequence number is assigned; host test asserts contiguous sequence numbers around a 95 frame.
- *Risk*: a thermostat or PM=95 request still leaks ID 95 through telemetry or MQTT. *Mitigation*: the outputs filter 95 (structured data, telemetry recorder, MQTT, HA, REST, dashboard API); the bus frame itself is still forwarded untouched as ADR-378 requires, and manual PM=95 stays local.

## Open Questions

- [ ] If a thermostat on the gateway leaves no free turn in the first 30 minutes after boot, may the gateway pre-empt a thermostat frame to meet the 30-minute deadline, or does the rule stay 'first free turn, retry until done, status shows not read yet'? Put to Robert by the coordinator 2027-01-02; our advice: no pre-emption (ADR-378 and ADR-179 free-slot rules), document the status and retry.
- [ ] Should the Classic/PIC path get an active one-shot later? The PIC firmware 6.6 and 6.8 support StringCharacter for 93/94/95, firmware 5.8 does not (93/94 are ordinary words, index 0 only); the PM= chain (`pmChainTick`/`s_prioSlotAnswered`) treats the first answer as the end, so an active PIC read needs that fixed first. Not in 2.1.0; separate task if Robert asks.

## Related Decisions

- **ADR-358 (OT-Direct discovery mode probes the boiler's Data-IDs in thermostat slots)**: this ADR amends that decision: string Data-IDs 93, 94 and 95 are excluded from the probe candidates and never marked supported by an own probe.
- **ADR-066 (Thermostat auto-detection master mode)**, **ADR-068 (OT-Direct schedule tuning constants)** and **ADR-179 (name the owner of the control setpoint while SAT is enabled)**: the poll table loses the three string entries; the scheduler, intervals and slot rules stay as they are.
- **ADR-378 (OT-Direct as master sends about one frame per second, in fair turns)**: this ADR amends ADR-378 in one narrow point: the rule "Change the three-answer rule, the table sizes, ..." would forbid removing the three entries from the table; ADR-440 removes entries 93, 94 and 95 from `otSchedule`, so the table size changes by three. No interval, queue size, merging, peek rule or fairness rule changes. Removing three rows (104 to 101 rows in use) shifts the turns a little; the measured longest times in the host test are the documented consequence, and ADR-378's Accepted table is left untouched: normal boiler, WRITE MsgID 1 in the first 20 minutes 21 s to 22 s, slow group 604 s to 610 s and then 605 s to 607 s; a boiler that answers every ID, slow group 851 s to 844 s and 860 s to 855 s, MsgID 25 21 s to 20 s; two reads of MsgID 25 (SAT's 60 s limit) 41 s to 39 s and 33 s stays 33 s (`tests/test_otd_slow_sending_3774.py` thresholds follow the new table).

## References

- OpenTherm Protocol Specification v4.2, paragraph 5.3.2 (`docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1737-1790`) and the Data-ID table (`:1368-1384`).
- `src/OTGW-firmware/OTDirect.ino:612` (slow interval), `:816-819` (the three schedule entries), `:2319` and `:2645` (loopback cannot exercise 93/94), `:2778-2799` (PM= string chain, stops at HB-1), `:2963-2971` (`otdReadRequestData`), `:3816-3820` (scheduler also in gateway mode), `:5859-5887` (PM= path through the command queue).
- `src/OTGW-firmware/MQTTHaDiscovery.cpp:1144-1152`, `:1702-1704` (brand u8 entities and counts), `:3953-4013` (`kRetiredSatEntities` pattern for clearing retained broker configs).
- `src/OTGW-firmware/RemoteTelemetryDevice.h:915 ff` and `:984-985` (every captured OT frame gets a sequence number; a gap counts as a lost frame).
- `tests/test_otd_pm_chain_tsp.py`; `data/v2.js`, `scripts/tests/baseline_coverage.json`, `docs/c4/c4-code-otgw-core.md` (other places naming these IDs).
- Tasks: TASK-4069 (dashboard and firmware question), TASK-4071 (the 2.1.0 fix, now including the mandatory boot read; TASK-4072 was folded into it after Robert's decision, entry 743), TASK-3560 (ADR-358 implementation that carries the exclusion).
