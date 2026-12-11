---
id: TASK-3409
title: >-
  Field check of the SAT flow hand-back on a unit with a boiler: valid flow
  without hand-back, resume after the flow is back, PM=25 during the hand-back
  (TASK-3036 follow-up)
status: To Do
assignee: []
created_date: '2026-12-11T11:22:41Z'
labels:
  - sat
  - needs-hardware
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1343000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3036 AC2, option C of the question BlueFlame put to Robert (DM 1580901082597695588). Robert chose B in DM 1580906614490136617, which waives the bench half of AC2; this task keeps the evidence gap visible. Three parts of the flow hand-back need a boiler on the wire and were not benched, because a replayed or loopback line never feeds the flow temperature (MsgID 25) and the SAT simulation always reports the flow as valid: (1) a valid flow feed does not cause a hand-back, (2) SAT resumes in the mode it had once the flow is back (register entry 624, ADR-333), (3) while handed back SAT keeps asking for MsgID 25 (PM=25, register entry 621). The host tests on the real code (26 loop, 15 hand-back and 11 resume tests, counts of otgw-dev, not run by otgw-docs) cover the logic, not the wire. Risk that stays: a fault in 'valid flow without hand-back' stays invisible until a field unit shows it. Needs a field unit with a boiler (a tester's or the maintainer's own) that runs a build containing the TASK-3036 fix; name the unit by its 4-character name only, never by a full id or an IP address. Milestone 2.1.0 and label needs-hardware, the same pattern as TASK-3393: not part of the 2.0.0 stable gate unless Robert says so. TASK-1654 (second OTGW32 as boiler simulator) stays To Do and is not built.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A field unit with a boiler runs a build that contains the TASK-3036 flow hand-back; the build (githash) and the unit's 4-character name are in the build ledger line for this check
- [ ] #2 Valid flow without hand-back: in a capture of that unit over at least one heating run in which MsgID 25 is answered valid, SAT sends no hand-back commands and logs no flow hand-back line during the run (counts from the transcript and the OT frames are quoted)
- [ ] #3 Resume: when the flow feed is lost or Data-Invalid on that unit, or arrives late after a boot, the capture shows one hand-back and, after a valid MsgID 25 returns, SAT resuming in the mode it had before; if no such event occurs within the observation window this AC stays open and the window is recorded in the notes
- [ ] #4 PM=25: in the capture of a hand-back from the previous AC, SAT keeps asking for MsgID 25 (PM=25 frames counted) while handed back and the thermostat keeps control
<!-- AC:END -->
