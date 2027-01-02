---
id: "ADR-440"
title: "OT-Direct reads the boiler identity outside its poll table and shows brand, version and serial number as text (amends ADR-224, ADR-302, ADR-358, ADR-378, ADR-383 and ADR-422)"
status: "Accepted"
date: "2027-01-02"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-066"
  - "ADR-068"
  - "ADR-179"
  - "ADR-358"
  - "ADR-378"
  - "ADR-224"
  - "ADR-302"
  - "ADR-383"
  - "ADR-422"
  - "ADR-443"
topics:
  - "opentherm"
  - "ot-direct"
  - "boiler identity"
  - "thermostat identity"
  - "string data-ids"
  - "serial number"
  - "remote telemetry"
  - "home assistant discovery"
aliases:
  - "ID 2"
  - "ID 3"
  - "ID 93"
  - "ID 94"
  - "ID 95"
  - "ID 126"
  - "ID 127"
  - "Brand Serial Number"
  - "Unknown, not seen"
  - "TASK-4071"
  - "TASK-4072"
components:
  - "OT-Direct poll schedule"
  - "OT-Direct own reads"
  - "OT-Direct discovery probe"
  - "Home Assistant discovery"
  - "REST API"
symbols:
  - "otSchedule"
  - "scheduleMasterRequest"
  - "otdAltSlotTaken"
  - "otdRetSlotTaken"
  - "otBoilerCacheStore"
  - "OtBrandRead"
  - "OtBrandString"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-440 OT-Direct reads the boiler identity outside its poll table and shows brand, version and serial number as text (amends ADR-224, ADR-302, ADR-358, ADR-378, ADR-383 and ADR-422)

## Status

Accepted, 2027-01-02.

**Decision Maker:** User: Robert (the plan of 2027-01-02, register entries 756 to 759, and his messages quoted below). The technique is worked out by Claude-dev.

## Status History

```yaml
status_history:
  - date: 2027-01-02
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal, the strings out of the poll table and the serial number never shown
    changed_via: adr-kit
  - date: 2027-01-02
    status: Proposed
    changed_by: "Agent: Claude (otgw-dev)"
    reason: Rewritten before acceptance. Robert approved the complete plan for 2/126, 3/127 and 93/94/95, wants the serial number everywhere, and takes 3 and 127 out of the poll table
    changed_via: adr-kit
  - date: 2027-01-02
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, 21:33 (DM 1589018782691627291): \"Ja, ik accepteer ADR-440\", to the question of DM 1589018271968137219, without the short takeover of the bus, which gets a record of its own. Then, 21:40 (DM 1589020530449584230): \"A\", to the question of DM 1589020402167058657: the six raw sensors stay, and his yes counts with that. The Must about new keys in the language packs came three minutes after the first yes; he was told (DM 1589019838007746633) and answered \"Helemaal goed.\" (DM 1589020121584894044). Clarifications of points 2 and 10 and of the Must about the recorder, from the code by Claude-dev, came in after his yes, before this record landed. They change none of his choices."
    changed_via: adr-kit lifecycle
```

## Context

Terms: OpenTherm (OT) is the protocol between thermostat and boiler. A MsgID (message ID, in the specification Data-ID) says what a frame is about. HB and LB are the high and the low byte of its data. OT-Direct is the OpenTherm engine of the OTGW32: as *master* it asks the boiler itself, as *gateway* it sits between a thermostat and the boiler, in *monitor* mode it only listens. HA is Home Assistant. SAT is the Smart Autotune Thermostat in the firmware.

Seven MsgIDs say who is on the bus:

| MsgID | Says | Comes from |
| --- | --- | --- |
| 2, 126 | member ID and flags, product type and version of the thermostat | the thermostat writes them, nobody can ask for them |
| 3, 127 | member ID and flags, product type and version of the boiler | the boiler, when asked |
| 93, 94, 95 | brand name, brand version and serial number of the boiler | the boiler, one character per question (OpenTherm v4.2, paragraph 5.3.2) |

Until now OT-Direct asks 3, 127, 93, 94 and 95 every 10 minutes from its poll table (`R_ENTRY` rows in `OTDirect.ino`). That is wrong in two ways.

- **A text cannot be polled.** The question for 93, 94 or 95 holds the position of the character. The table always asks position 0, so it only ever got the length and the first letter. HA showed those as six numbers without meaning.
- **3 and 127 do not change.** Robert, 2027-01-02 20:07: "Dat patroon mag je alleen handhaven als het zinvol is, het lijkt mij overbodig om statische gegevens elke 10minuten opnieuw uit te lezen overigens."

What the recordings of remote telemetry show (read on 2027-01-02 for the plan): one unit had a few frames of 93, 94 and 95, and no thermostat asked for them. So listening alone never gives the texts. Of 18 thermostats 14 ask MsgID 3 in every quarter of an hour and 4 never or hardly ever; 4 of 18 ask 127. One boiler answered member ID 140 in 524 frames and 148 in one: a single answer can be damaged.

In gateway mode the gateway may only ask in the turn of a question that the boiler does not know (TASK-1707, a *free slot*). Of 7 recorded thermostats 2 never leave one. All 7 ask MsgID 25 every 3 to 12 s, with 37 s as the longest time in between (32 to 100 minutes each).

What is left open by the specification: the high byte of the answer is called the highest position, but the example "boiler" (6 letters) answers 6, the length. Both readings exist.

Before the first version of this ADR the serial number was to stay out of every output. Robert withdrew that on 2027-01-02 19:07 (DM 1588981855338893444): "Ja, ik wil 95, ook in remote telemetry, home assistant en MQTT."

## Decision

OT-Direct asks MsgID 3, 127, 93, 94 and 95 from one own read after a start, no longer from its poll table, and shows the brand, version and serial number of the boiler as text on every output.

1. **Out of the poll table.** The five rows go. MsgID 2 and 126 were never asked.
2. **One own read, in the order 3, 127, 93, 94, 95.** It asks one question at a time, behind commands and MsgID 0 and 25. MsgID 3 may also take a turn of the table between the start commands of SAT, because commands and table already take turns (ADR-378); the other four wait until no command is left. As master those four also wait for the first round of the poll table. As gateway they do not: with few free slots that round takes hours, and the read would miss the 30 minutes of point 3; there point 8 shares the turns. An ID that the user marked as unknown with `UI=` is not asked, as in the table until now.
3. **When it starts.** MsgID 3 right after the start, so that the boiler is known as soon as possible. The others after 15 minutes of listening. The read starts within 30 minutes; how long it takes is free. Robert, 2027-01-02 20:45 (DMs 1589006474678509770, 1589006565078339840 and 1589006649530646720) for MsgID 3; the 15 and 30 minutes are in his approved plan. What the thermostat asked in the meantime counts, and is not asked again.
4. **MsgID 3 and 127: two equal answers.** An ID is asked until two answers in a row are equal, so one damaged frame is never taken for a brand. Unknown-DataID counts as an answer; Data-Invalid does not, because a boiler that starts up may give it. The answer in the handshake at the start does not count either: it does not reach the value cache, where `otDirectBoilerPresent()` and `otIsVentSlave()` look. Answers to questions of the thermostat count too. The identity of point 11 shows a value only after two equal answers. SAT, MQTT and the web page keep using the last answer, as now.
5. **Patience.** Between two questions for the same ID are 10 s, then 20, 40, 80 s and so on up to 600 s, when the boiler is silent and when its answers keep differing. After a silence the first answer sets it back to 10 s. In gateway mode the question also has to wait for a turn.
6. **Again once a day** for 3 and 127 (Robert, 20:45: once a day is fine). One question is enough while the answer equals the kept one. Also when a later answer differs from the kept one, and when a change of mode or `GW=R` cleared the kept answers.
7. **The texts.** Position 0 first, then the two positions that tell where the text ends (HB+1 and HB), then the letters in between. A character behind the end means that this boiler uses the ID for something else, and then there is no text. At most 50 positions per text, 5 tries per position and 160 questions per start. Brand and version have at least 2 characters, the serial number at least 1. Each text is read once per start.
8. **Turns.** As master at most one question per 10 s. As gateway with a thermostat only in a free slot, and every other one while any entry of the poll table is due. Until now only the fast values (MsgID 25, 28 and 17) got a slot in between, so the pressure (18) and the hot water temperature (26) could wait for hours.
9. **No free slot for 2 minutes: the route of ADR-224**, only for the read after a start, not for the daily one. The question of the thermostat for MsgID 25 or 28 then carries one question of ours, and the thermostat gets the last value of the boiler. Robert, 2027-01-02 19:04 (DM 1588981418057400351): "Ja, mee eens." The limits:
   - that value is at most 15 s old;
   - at most one question of ours per 30 s on this route, so with the read of MsgID 28 of ADR-224 at most two per 30 s, as in ADR-383 and ADR-422;
   - never a question of ours right after another replaced question for the same MsgID. The reads of ADR-224, ADR-383 and ADR-422 keep their own rules and go first;
   - with SAT enabled only while SAT has a fresh flow temperature and the gateway does not have to read MsgID 25 itself.
10. **Every output.** REST (Representational State Transfer), the raw MQTT (Message Queuing Telemetry Transport) topic `otmessage`, three retained MQTT topics with three diagnostic text sensors in HA, the log on the unit and remote telemetry. The six raw number sensors of 93, 94 and 95 stay next to them (Robert, 2027-01-02 21:40). HA gets them as now, with the first frame of that MsgID; the three text sensors are always there. They show the high and the low byte of the last answer: a position or the length, and a letter as a number. They change while the texts are read, and then keep the last step until somebody asks again; before, they came back every 10 minutes. The serial number goes into remote telemetry only with version 2 of the consent text (Robert, 2027-01-02 21:20). After a start the texts say "Unknown, not seen" until there is a complete text, also where the broker still had the text of before.
11. **Identity in one answer.** `GET /api/v2/otgw/identity` gives what is known of boiler and thermostat: member ID, flags, product type, product version and the three texts. What was not seen is left out. For MsgID 2 and 126 the last frame of the thermostat counts, because nobody can ask it again.
12. **The value cache keeps none of 93, 94 and 95.** It holds one value per ID and does not know the position, so a thermostat would get the wrong letter from it.

Not in this decision: names of makers, the web page and taking over the bus for a moment (TASK-4075), the PIC (TASK-4076), an estimate of the thermostat (TASK-4080).

## Decision Contract

### Must

- Keep exactly one frame to the boiler per frame of the thermostat in gateway mode.
- Use one function that says which own question is due, for the turn as master, the free slot and the route of point 9.
- Give a character only to the position of the question that it answers; an answer without its question is dropped.
- Keep what used the repeated answer of 3 and 127 working: the make detection of SAT, the pump line in the SAT status (ADR-251), the hot water tank bit, `otDirectBoilerPresent()`, the faster poll of MsgID 70 and 71 for a ventilation unit, MQTT and REST.
- Publish the kept values of 3 and 127 again when MQTT connects for the first time, when Home Assistant says "online" and after a long outage of the broker. They are not retained.
- Raise `CONSENT_VER_CURRENT` to 2 and name the serial number in the consent text, in the same build that first records MsgID 95. Until then the recorder skips MsgID 95, also in the two raw topics `BrandSerialNumber_hb_u8` and `BrandSerialNumber_lb_u8`: they hold the serial number letter by letter.
- Give the changed sentences of the consent text new keys in the language packs, so that an older pack shows the approved English sentence and not the old one. The page may load a pack of another release, and a text from a pack goes before the built-in one.
- Keep the six raw HA entities and their topics as they are, with the same names, so that an automation that uses them keeps working.
- Keep 93, 94 and 95 out of the probe of ADR-358: one answer at position 0 says nothing about a text.

### Must Not

- Ask for 127, 93, 94 or 95 in the first 15 minutes after a start.
- Ask anything in monitor mode, or while SAT simulation or a replayed recording keeps frames off the bus. In loopback mode only 3 and 127 are asked, of the simulated boiler: the value cache, MQTT, REST and the web page use them there too.
- Replace a write, or a question for another ID than 25 and 28, for an own read on the route of point 9. Answer the thermostat on that route with a value older than 15 s.
- Let the route of point 9 bring SAT to its limit of 60 s without a flow temperature. A replaced question for MsgID 25 counts as a question of the thermostat (`satPm25NoteFrame()`), so the gateway would not step in by itself for 45 s.
- Show a text that is not complete, or a text with a character outside printable ASCII.

### Exceptions

- `PM=` by hand keeps working at any time, also in the first 15 minutes, and its answers fill the same texts.
- The handshake as master at the start reads MsgID 3 as it does now.
- The raw stream on port 25238 is not touched.

### Verification

Guideline-level (ADR-080): no gate of its own; host tests on the real code are the check. Each was or will be red on the code before its change.

- `tests/test_ot_brand_text_4071.py`: the texts from frames, every output, the tables.
- `tests/test_otd_brand_boot_read_4071.py`: the own read with a simulated boiler and thermostat, as master and gateway: order, start, patience, two equal answers, once a day, no free slot. With SAT on and a thermostat that asks MsgID 25 every 12, 15 and 20 s, and with one lost answer after a replaced question, the flow temperature for SAT never gets older than 60 s. With a thermostat that never asks MsgID 25, a lost read of 25 by the gateway is tried again after 10 s, also while our questions go on.
- `tests/test_otd_slow_sending_3774.py`: the longest times of ADR-378 with the smaller table.
- Not covered by a host test: a real boiler. That is for the field.

## Alternatives Considered

- **Leave the rows in the table.** Rejected: 720 frames a day as master for five IDs, of which three can never give their text that way.
- **Listen only.** Rejected: in the recordings no thermostat asked for the texts, and 4 of 18 hardly ever ask for MsgID 3.
- **Read a text again on a schedule.** Rejected: up to 150 questions each time for something that does not change.
- **Ask 3 and 127 once per start.** Rejected: one damaged answer would stay until the next start, and the dashboard drops a value after the 30 days of ADR-302.
- **Also wait 15 minutes with MsgID 3.** Rejected by Robert: with the make on Auto, SAT takes its special settings for some makes from this answer, and would run without them for 15 minutes.
- **Keep the serial number out of every output** (the first version of this ADR). Rejected by Robert, see the Context.
- **Take over the bus when there is no free slot.** Not here: it is a larger step with its own risks, so it gets its own ADR (TASK-4075).

## Consequences

**Positive**

- As master 5 turns per 10 minutes go to values that do change. ADR-378 sends one frame per second either way, so there are not fewer frames. In their place come at most 160 questions after a start and 2 a day.
- Brand, version and serial number become readable. The raw numbers stay, as for the other MsgIDs.
- A new boiler, or another one after service, shows within a day without a restart.
- A damaged answer to MsgID 3 is asked again after about 10 s as master, and in the next turn that is free as gateway. Until now the wrong make could stay with SAT until the next turn of the table, 10 minutes later.

**Negative**

- After the update remote telemetry is silent on every gateway whose user said yes before, until the user answers again. The dashboard shows fewer units for a while.
- The six raw number sensors stand still after the read. That can look like a fault, but it is the last step of the read.
- The raw numbers of the serial number are visible in MQTT and HA too. Robert wants the serial number there (2027-01-02 19:07).
- After every start the retained texts on the broker say "Unknown, not seen" for at least 15 minutes, and for longer when the boiler has long texts: three texts of 50 characters take about 25 minutes more as master.
- A boiler that is changed without a restart is known with the old identity for up to a day.
- On the route of point 9 the thermostat gets a temperature that is up to 15 s old, at most once per 30 s. 160 questions take 80 minutes that way. A boiler with a name, a version and a serial number of 36 characters together takes about 20 minutes.
- In a gateway with two free slots per 90 s, 160 questions take 4 hours, because every other slot goes to the poll table.
- Without a free slot, MsgID 3 and 127 are not asked again every day. Most thermostats ask MsgID 3 themselves.
- A thermostat that leaves no free slot and asks neither 25 nor 28 gives no turn at all. Then the texts stay "Unknown, not seen", and REST says `not_read_yet`.
- The turns of ADR-378 fall a little differently with five rows less. The measured times go into TASK-4071.

**Risks and mitigations**

- *Risk*: a boiler stumbles over questions that it does not know. *Mitigation*: one question per 10 s at most as master, patience up to 600 s, 5 tries per position, and no second read of a text in the same start.
- *Risk*: a damaged letter stays until the next start, because every letter is asked once. The parity bit does not see two changed bits; that is how 140 became 148. If every boiler were like that one (1 in 525), 7 % of the boilers with 36 characters would show a wrong one. *Mitigation*: none for now. Reading every letter twice doubles the questions. It can be added when the recordings show damaged texts.
- *Risk*: the serial number identifies a household. *Mitigation*: this ADR names every place where it goes, the privacy text says so, and remote telemetry carries it only after a yes to version 2 of the consent text.

## Open Questions

- [x] **Remote telemetry and consent.** DECIDED: A, by Robert on 2027-01-02, 21:20 (DM 1589015673135435971, "A", to the question in DM 1589012446469685328). ADR-302 says that the telemetry ID is the only identity in the collection point, and the consent text named temperatures, setpoints and flame, not a serial number. The consent text now names the serial number of the boiler and its version goes from 1 to 2. Everybody who said yes before is asked once more, and that gateway sends nothing until the answer. Brand and version (93 and 94) fall outside the question, as it said itself; the recorder keeps recording them as now. Robert approved the two changes in the English text at 21:28 (DM 1589017478225338460, "Ja", to DM 1589017138910199892): the brand, version and serial number of the boiler are named under what is sent, and the serial number in the sentence about what can point to one household. Not chosen: (B) change the text without a new version, so that existing users do not hear it; (C) keep the serial number out of remote telemetry.

## Related Decisions

- **ADR-224**, **ADR-383** and **ADR-422** (reads of MsgID 28 and 25 in the slot of a supported question): point 9 amends them. The same kind of slot may also carry an own read of an identity ID, also while SAT is off and with a shorter age limit. The maximum of two replaced questions per 30 s stays and is shared. Their reads of 25 and 28 go first and do not change.
- **ADR-302** (what remote telemetry collects): decision 3 is amended. The serial number of the boiler is a second identity in the collection point, next to the telemetry ID, and stays the same after a new telemetry ID. The retention and the deletion on request cover it. The rule of decision 1, that a new text version asks again, is used and does not change.
- **ADR-358** (probing the MsgIDs of the boiler): amended, 93, 94 and 95 are no candidates.
- **ADR-378** (fair turns as master): amended in one point. It forbids a change of the table sizes; five rows go. Intervals, queue and the order of turns do not change.
- **ADR-251** (the pump line is for display only): not changed.

## References

- OpenTherm Protocol Specification v4.2, paragraph 5.3.2, `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1737-1790`, and the table of Data-IDs, `:1368-1384`.
- `src/OTGW-firmware/OTBrandText.h` (texts and own read), `src/OTGW-firmware/OTDirect.ino` (`otSchedule`, `scheduleMasterRequest()`, `otdAltSlotTaken()`, `otdRetSlotTaken()`, `otBoilerCacheStore()`), `src/OTGW-firmware/OTGW-Core.ino` (block "brand text"), `src/OTGW-firmware/MQTTHaDiscovery.cpp` (the six raw sensors and the three text sensors).
- TASK-4071 (this change, with the measurements), TASK-4069 (dashboard), TASK-4075, TASK-4076, TASK-4080 (what follows), TASK-3580 (publishing a kept value again).
