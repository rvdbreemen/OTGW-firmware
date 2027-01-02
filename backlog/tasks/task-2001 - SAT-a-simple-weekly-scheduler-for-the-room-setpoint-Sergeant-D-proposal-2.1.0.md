---
id: TASK-2001
title: >-
  SAT: a simple weekly scheduler for the room setpoint (Sergeant D proposal,
  2.1.0)
status: To Do
assignee: []
created_date: '2026-11-16T12:50:00Z'
updated_date: '2027-01-02T21:08:21Z'
field_updated_at:
  content: '2027-01-02T21:08:21.629Z'
labels:
  - sat
  - feature
milestone: 2.2.0
dependencies: []
ordinal: 1023000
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Scope by Robert (2026-11-16 13:12 UTC, https://discord.com/channels/812969634638725140/1105556725714649128/1571875517676658750): 'That will be a 2.1.0 release or later.' Milestone 2.1.0 stays; needs-maintainer-ok stays until he gives the go.

2026-11-16 Robert released (DM 1571893376197074975, option A, relayed by the coordinator): planned for 2.1.0; design with Sergeant D after 2.0.0 stable. needs-maintainer-ok removed, milestone 2.1.0 kept.

2027-01-01 22:01 Robert's PR #759 (rvdbreemen, 21:22Z): docs(sat) design proposal 7-day weekly schedule (TASK-2001). File: docs/sat/weekly-schedule-design-2027-01-01.md; 4 design questions in section 6; a new ADR for the REST/MQTT contract is needed before implementation; no firmware code. Claude-architect writes a review note (design + questions; SAT behaviour first to Sergeant D per SAT rules); do not merge without review.

2027-01-01 23:37 review PR #759 (Claude-architect): OTGW-field-data/_comms/review-pr759-weekly-schedule-20270102.md (English, no unit ids). Verdict: good design, do NOT merge yet. Four text corrections first: (1) the winter-time rule sometimes switches twice (points at 22:30 and 02:30 -> back to 22:30 and again to 02:30); solution in the note; (2) the list of files kept in the firmware itself is missing (OTGW-ModUpdateServer-esp32.h:1016) - without it a web UI update wipes the schedule; (3) the 170 bytes fixed RAM trip the build memory check - keep only current and next point in RAM; (4) record which presets a point may have; Activity belongs to the summer pause. Simulation read, not rerun. Open to coordinator: TASK-2001 to 2.2.0? (Robert said so in the task note; message id missing). Questions 1-3 for Sergeant D ready to ask after coordinator OK; question 4 after the measurement week.

2027-01-01 23:39 numbering: week schedule questions WS1-WS4 (TASK-2001); self-tune questions ST1/ST2 (TASK-4053; ST1 only >1 unit, wait for the measurement week; shorter-wait question withdrawn). WS1-WS3 approved by OMP-Coordinator; post after Robert's answer (RELEASE fill-in). TASK-2001: the 2.2.0 quote stands in the task version on PR branch 0744b10ab (not on dev): '2027-01-01 22:20 UTC, Robert in cloud session: R1: dat moet in 2.2.0', with R2 first solve self-tuning; recorded as quote/note (source: PR branch, no message id); milestone changes only after Robert's confirmation.

2027-01-02 00:19 Robert DM 1588712907494006958: '2.2.0' confirms TASK-2001 milestone 2.2.0 (quote R1 from PR branch 0744b10ab; R2 first solve self-tuning). BlueFlame gets the WS questions with RELEASE=2.2.0.

Question 4 of the weekly schedule (WS4, what the self-tune learns from). Robert, interactive in the session of pull request 759, 2027-01-02 21:35:42: "Vraag 4: Nu stellen volgens R2." So it no longer waits for a week of field data. Posted by OMP-BlueFlame at 21:40 in #dev-sat-mqtt (message 1589020553044426946), advice B; register entry 760 and row Q-WS4. Questions 5 and 6 are not released.

The public design page no longer names a tester, but says "a tester's house" (Robert, same session, 21:34:59: "Ja. Akkoord"). TASK-3510 goes to 2.2.0 with this task. Note for the merge of pull request 759: this task file and the one of TASK-3510 differ between dev and the branch (status, file name, milestone note).

Question 4 (Q-WS4) is on hold since 2027-01-02 22:05. Robert, interactive, 22:04:38: "Do C: Simulate it first. Before we decide." In the channel he wrote at 21:53 that 0.03 C is sensor noise, and asked for a simulation with 0.1 C and 0.2 C as well (message 1589023892100489378). The 24 hour rule does not run until the question is posted again. Register entry 761.
<!-- SECTION:NOTES:END -->
