---
id: TASK-3560
title: >-
  OT-Direct Discovery Mode: probe the boiler Data-IDs in thermostat slots,
  remember the answers and poll the IDs the thermostat never asks (OTGW32 only,
  default off)
status: To Do
assignee: []
created_date: '2026-12-18T07:30:43Z'
updated_date: '2027-01-02T15:05:46Z'
field_updated_at:
  content: '2027-01-02T15:05:46.442Z'
labels:
  - needs-maintainer-ok
  - tester-request
  - github-not
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1459000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tester with a Nefit boiler on OT-Direct (OTGW32) reports Data-ID 18 and Data-ID 26 empty in gateway mode and visible in master mode. His screenshot shows OT Support cell 18, value 2.10 bar, Boiler Read ack, thermostat row empty. His hypothesis: the thermostat never asks, so the gateway could ask itself. Known in code: OT-Direct implements PM= for any Data-ID 0-255 (OTDirect.ino:2090-2095); the answers of ID 18 and ID 26 are parsed (OTGW-Core.ino:5333 and :5344); ADR-224 reads ID 28 in a thermostat slot as a precedent. Not verified: that his boiler answers 18 and 26 in gateway mode, his firmware version, and how often the gateway may ask without disturbing the thermostat slot timing.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Decision recorded: Robert's answers (interactive, 2026-12-18 08:35 and 08:46-08:47) are quoted in the notes
- [ ] #2 Spike first: host test of the slot and probe decision rule, shown red first on a rule that probes a mandatory ID, probes twice in one donor slot, marks Data-Invalid unsupported, runs on a PIC boot or keeps probing after a boiler timeout, then green on the rule (ADR-358)
- [x] #3 ADR-358 (Proposed, via adr-kit, never self-accepted) answers its open questions before any code: slot rule, probe order and rate, verdict rules, persisted list, reset command, polling tiers, runtime gate isOTDirectEnabled(); accepted by Robert with a second reader
- [ ] #4 Host tests green after implementation: one probe per ID, Unknown-DataID survives a reboot (file round trip), the schedule is seeded from the list at boot, the reset command clears it, the manual UI= list wins, and with the setting off there is zero extra frame
- [ ] #5 Bench with a thermostat simulator and a boiler simulator by the bench-tester: frame counts per side before and after show 0 thermostat frames lost or retried, the delay of forwarded frames is within the 7 ms rule (TASK-3522 histogram or logic analyzer), a 60 minute run, flash writes counted
- [ ] #6 Real boiler that answers IDs 18 and 26 (tester capture or any Nefit boiler): the discovered list shows them and their values appear in gateway mode
- [ ] #7 No change on the Classic or PIC: a test shows the discovery code path is unreachable on a PIC boot and the setting is not offered there
- [ ] #8 Settings UI and help text in English, default off documented, MANUAL updated; MQTT and Home Assistant entities appear only for IDs with a valid value
- [ ] #9 Done only with evidence per AC from the session that produced it (build output, test run, capture, frame counts); a bench AC may be waived only in Robert's own words in the form Waiver AC<N> (Robert, interactive HH:MM): "<his words>" for "<AC text>"
- [ ] #10 Learning phase, host test red first: no own Data-ID request (discovery probe) before 30 minutes of passive listening in gateway mode with the bus online and a thermostat talking, an own request only after; red on a rule that probes at minute 29 or while the bus is offline or in master mode, green on the rule
- [ ] #11 Bench on .76 with the real thermostat setup (bench-tester, passive for 30 minutes): the learning status counts up, the discovery sent-frame counter stays 0 during learning, and the recorded frame counts per Data-ID, the boiler answer types (ack, Unknown-DataID, Data-Invalid) and the real thermostat read rate are captured and attached
- [ ] #12 Host test of an ID that acks 0.0 forever (read-ack with value 0.00, as ID 26 and ID 17 in the first master mode capture): the state machine marks it acked, does not probe it again and does not loop, polls it at the slowest tier, sets the constant-zero mark after N samples, and a later non-zero value clears the mark; a constant zero is never presented as a plain measurement
- [ ] #13 String Data-IDs 93, 94 and 95 are excluded from the discovery probe candidates and from the seeded poll list: the probe decision rule never selects them and an own probe never marks them supported (ADR-440; host test fails if any of 93/94/95 is chosen)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Origin: this is a request from a tester, not a decision and not released. Labelled needs-maintainer-ok until Robert decides.

Milestone 2.1.0 (not 2.0.0). Created by otgw-poc-dev at the coordinator's request, 2026-12-18 08:30. No code, build, bench or push done.

Decision, Robert, interactive 2026-12-18 08:35 (via the coordinator, AskUserQuestion), question 1 principle. His pick: "Ja, opt-in met eigen ID-lijst". Reading: a new setting, default off, the user chooses the Data-IDs, in OT-Direct gateway mode only (no change for anyone else).

Question 2 timing. His pick: "Alleen in vrij slot, met terugval". Reading: only after a completed thermostat exchange, at most 1 extra request per round, stop when the thermostat or the boiler falters (precedent ADR-224).

Question 3 evidence per ID. His pick: "Eerst één proefvraag, daarna alleen als ondersteund". Reading: one probe per ID; Unknown-DataID or Data-Invalid stops it for that ID and the result is remembered.

Question 4 release. His pick: "2.0.0" (milestone changed from 2.1.0 to 2.0.0). The recommendation put to him was 2.1.0. Risk that stays: OT-Direct slot timing is under investigation, so the design and an ADR (Proposed) come first, before any code.

Owner left unassigned; the coordinator assigns otgw-dev after TASK-3537 is pushed. Still a tester request, not released.

Scope extension, Robert, interactive 2026-12-18 08:46-08:47 (via the coordinator, CLI), verbatim: "Kijk eens goed naar de OTGW32 Master Mode. Ik zie in de feedback van de gebruiker dat alle message ID's opgevraagd worden in de Master Mode. En dat daarmee ook duidelijk geworden is welke hij ondersteunt. Kan je zo'n Discovery Mode in de OTGW32 inbouwen? Om erachter te komen welke berichten ondersteund worden. En dit dan automatisch in vrije slots runnen. En dat dan onthouden en een lijst opbouwen van alle ondersteunde berichten. Berichten die dan niet door de thermostaat opgevraagd worden, kunnen dan door de firmware opgevraagd worden."

Same session, verbatim: "Deze specifieke Discovery Mode zou dus echt iets zijn voor de OTGW 32 en niet in de OTGW Classic voorkomen."

Task retitled to the discovery scope. The four 08:35 picks stay as constraints: opt-in with own ID list, free slot only with fallback, one probe per ID then only if supported, release 2.0.0. Milestone stays 2.0.0, ADR Proposed first. ACs are a draft; otgw-architect refines the list later.

Coordinator's reading (not Robert's words): discovery is OFF by default (opt-in), because the 08:35 pick 'opt-in' demands it. Robert can overrule.

2026-12-18 (otgw-architect): scope widened by Robert, interactive 08:46 to 08:47 (relayed by the coordinator, verbatim): "Kan je zo'n Discovery Mode in de OTGW32 inbouwen? Om erachter te komen welke berichten ondersteund worden. En dit dan automatisch in vrije slots runnen. En dat dan onthouden en een lijst opbouwen van alle ondersteunde berichten. Berichten die dan niet door de thermostaat opgevraagd worden, kunnen dan door de firmware opgevraagd worden." And: "Deze specifieke Discovery Mode zou dus echt iets zijn voor de OTGW 32 en niet in de OTGW Classic voorkomen." His four answers of 08:35 stand (opt-in, free slot with fall-back, one probe per ID, 2.0.0).

Coordinator decisions 08:53: donor slot (ADR-224 pattern) is the slot rule; a request after a completed exchange is a later phase after TASK-3534.1, TASK-3535 and TASK-3516; default off, manual list wins, runtime OT-Direct gate, mandatory IDs never probed, Unknown-DataID definitive unsupported, Data-Invalid supported without value, timeout no verdict. Design: ADR-358 (Proposed). AC1 unchanged and ticked; AC2 to AC9 replace the old AC2 to AC6. No code before ADR-358 is accepted and the spike AC is green.

Robert, interactive 2026-12-18 09:00 (relayed by the coordinator, verbatim): "Dat vind ik een goed idee. Een soort learning mode van 30 minuten voordat je zelf message ID's gaat opvragen. En dat dan alleen in de gateway mode van de OTGW 32." Folded into ADR-358: a passive learning phase of 30 minutes in gateway mode of the OTGW32 only comes before any own Data-ID request (master mode keeps its schedule; Classic and PIC untouched). It also answers the open fact about the real thermostat read rate. Old AC2 (tester capture) and AC3 (settings UI text) were removed as duplicates of the new AC list.

2026-12-18 (otgw-architect): first tester capture (OTGW32 master mode, beta.642, counted by the communication officer, relayed by the coordinator 09:07): the boiler answers ID 26 and ID 17 32 of 32 times with read-ack and value 0.00, also while a tap ran and the flame was on; ID 18, 25, 28 and 19 follow the water. So read-ack is not proof of data. ADR-358 now says supported means acked, not carries data, and adds the presentation question; AC12 added. This capture is master mode and says nothing yet about gateway mode. Robert, interactive 09:07 (relayed by the coordinator, verbatim): "Accepteer ADR 358." The process rule applies first: Opus second reader, then adr accept.

2026-12-18 (otgw-architect): ADR-358 Accepted on dev e8b75a75d. Robert interactive 09:07 "Accepteer ADR 358." and interactive 09:15 "A: accepteren, grens vastleggen (Aanbevolen)" (relayed by the coordinator). Opus second reader found 2 blockers (1 fixed in text, 2 option A: first version works only when the thermostat reads non-mandatory IDs). AC3 ticked on that evidence; the remaining spike items are in the ADR section Spike Gates. Implementation is assigned by the coordinator later, spike first.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2027-01-02 (OMP-architect): ADR-440 (Proposed) amends ADR-358: Data-IDs 93, 94 and 95 are string IDs (request HB = character index, READ-ACK HB = length, LB = character, spec v4.2 5.3.2); discovery skips them and never marks them from an own probe; their text comes passively from thermostat frames and from an optional once-per-boot one-shot read of 93/94 only (default off) in the 2.1.0 task TASK-4071; ID 95 is never requested or exposed. Add the exclusion to the probe decision rule and its host test.
<!-- SECTION:NOTES:END -->
