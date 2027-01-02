---
id: TASK-2001
title: >-
  SAT: a simple weekly scheduler for the room setpoint (Sergeant D proposal,
  2.2.0)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-16T12:50:00Z'
updated_date: '2027-01-02T20:46:19Z'
field_updated_at:
  status: '2027-01-01T21:20:14.395Z'
  assignee: '2027-01-01T21:20:14.395Z'
  content: '2027-01-02T20:46:19.327Z'
labels:
  - sat
  - feature
milestone: 2.2.0
dependencies: []
ordinal: 1023000
workflow_history:
  - at: '2027-01-01T21:20:14Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposed by Sergeant D for a release after 2.0.0, #dev-sat-mqtt https://discord.com/channels/812969634638725140/1105556725714649128/1571866919152128041 (2026-11-16 12:37 UTC): 'A simple weekly scheduler for room setpoint'. Design to be worked out with him (one question per message with the scope line); Robert decides scope and priority.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Design agreed with Sergeant D and recorded as entries (time slots per weekday, interaction with presets and the HA thermostat card, behaviour across a reboot)
- [ ] #2 Robert's go recorded
- [ ] #3 Implementation with host tests red on the old code and green on the change, and a bench run
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Proposal, waits for the answers to the four questions and for Robert's go; no firmware code before that.
Design and market research: docs/sat/weekly-schedule-design-2027-01-01.md
1. Sergeant D and Robert answer the four questions in section 6 (content of a point, length of a manual change, open window, self-tune); record them as entries.
2. ADR for the REST and MQTT contract.
3. Point calculation as a pure function with host tests (week boundary, empty days, clock changes, restart, clock jump).
4. Storage in /sat/sat_schedule.json and REST, with tests for invalid input.
5. Connection to the target path, with tests for window, manual change, hold, SAT off and no valid time.
6. Measure the self-tune cost in simulation with and without a schedule.
7. MQTT and Home Assistant discovery.
8. Web UI editor and translations.
9. Bench run by the bench-tester, API docs and manual.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Scope by Robert (2026-11-16 13:12 UTC, https://discord.com/channels/812969634638725140/1105556725714649128/1571875517676658750): 'That will be a 2.1.0 release or later.' Milestone 2.1.0 stays; needs-maintainer-ok stays until he gives the go.

2026-11-16 Robert released (DM 1571893376197074975, option A, relayed by the coordinator): planned for 2.1.0; design with Sergeant D after 2.0.0 stable. needs-maintainer-ok removed, milestone 2.1.0 kept.

2027-01-01: Robert asked in a cloud session to work out a clock program for SAT with a 7-day schedule, after research into common thermostats. Design proposal written, no firmware code. No AC ticked: AC1 needs the answers of Sergeant D, AC2 the go of Robert on this plan.

2027-01-01: Robert answered in the cloud session, asked whether the four recommendations may go to Sergeant D as proposals: "Ja akkoord". This is not yet his go to build (AC2 stays open). Draft questions: docs/sat/research/2027-01-01-weekly-schedule-questions-draft.md. Not posted: the cloud session has no Discord and the comms session posts after the OK of the coordinator. Question 4 waits for the simulation result.

2027-01-01: simulation done (docs/sat/sim-2001/README.md, 450 runs). In a slow house (time constant 100 h) a day schedule makes a good curve too steep (0.8 to 1.4 or 1.6 in 42 days); fast and normal houses keep it. A settle limit of 8 hours helps but not with 8 points a day, and ADR-412 rejected 6 hours earlier. The advice on question 4 changed from A to B (direction to test); question 5 asks for a slow test house. Report in English for Sergeant D made on Robert's request.

2027-01-01 22:20 UTC, Robert in the cloud session (interactive), on the four questions of the report: 'R1: dat moet in 2.2.0', 'R2: ja, dat moet je echt oplossen. Kijk ook naar fix voor de nachtverlaging. Schijnbaar gebeurt het twee richtingen op.', 'R3: ja, dat is de juiste aanpak. En Gruijter is een goede kandidaat.', 'R4: ja'. So: release 2.2.0 (was 2.1.0); the self-tune problem is solved before the schedule ships, the night setback included; evidence is simulation first, then a public beta with data of a slow house, gruijter as candidate; no holiday period in the first version. AC2 stays open: building waits for the answers of Sergeant D.

2027-01-01 fix study (docs/sat/sim-2001/fix, README section 'Fix study'). Cause: the self-tune signal is almost only the PID P term (about 20 C water per C room error), so a room still moving toward the target reads as a curve error in both directions. Rules tried on the real control loop: room-moving (0.02 to 0.1 C per hour), Alex-like, VTherm-like. None passes the criterion. Final run, 72 cells: today 27 fail, room moving 0.03: 19 fail; drift of a right curve 9 cells today against 1; a curve starting at 2.0 is not corrected with a schedule under either. Options 1 to 4 in the README are for Sergeant D. Not run on a device. Robert asked (interactive) to check whether the approach of other controllers solves it for us: it does for the 40 h house (Alex-like), not for 100 and 200 h.

2027-01-02: questions draft and public page updated after Sergeant D's answers (questions 1 to 3 decided, Early Stop worked out in the design); open now: question 4 (self-tune, four options, advice B), 5 (slow test house), 6 (four details of the manual override). A three-agent check of page and draft against design and CSVs found errors that are corrected: the final-run seeds were not new for the rule of today, 2 of its 9 drift cells are in the 20 h house, and the room-moving rule has one fixed-target failure (20 h house from 2.0).

2027-01-02 (local session after teleport): the report page source is in docs/sat/sim-2001/page (template taken back from the published page, a rebuild gives the same 639 lines). Question 6 has a fifth point (a period that runs past a switch point, and Early Stop there) and the clock-time note for a restart, following design section 4.2 and section 4.6 rule 4. The public page is not republished with this yet.

2027-01-02 21:35 local, Robert in the session (interactive), three decisions: (1) 'Gruijter: Ja. Akkoord, verander in a tester's house': the report page and question 5 no longer name the tester (page version 1798922116-3c04). (2) 'Taak 3510 in 2.2.0'. (3) 'Vraag 4: Nu stellen volgens R2': question 4 (WS4 in the register) is asked now, the hold for a week of field data is lifted; text to post in docs/sat/research/2027-01-01-weekly-schedule-questions-draft.md, for the coordinator to approve and the comms session to post. Not posted from this session.

2027-01-02 21:45 local, Robert in the session (interactive): 'Zet alles in 2.2.0'. Applied to the tasks around the weekly schedule: TASK-2002 (preheat) 2.1.0 -> 2.2.0; TASK-3510 was moved at 21:35; TASK-2001 and TASK-4070 already had 2.2.0. Not moved: TASK-4053 (self-tune analysis per unit, In Review, 2.1.0), an analysis and no part of the schedule.
<!-- SECTION:NOTES:END -->
