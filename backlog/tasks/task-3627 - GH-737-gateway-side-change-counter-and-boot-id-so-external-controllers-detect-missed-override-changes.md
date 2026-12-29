---
id: TASK-3627
title: >-
  GH 737: gateway-side change counter and boot id so external controllers detect
  missed override changes
status: Done
assignee: []
created_date: '2026-12-21T09:24:08Z'
updated_date: '2026-12-29T19:37:39Z'
field_updated_at:
  content: '2026-12-29T19:37:39.807Z'
  status: '2026-12-29T19:37:39.807Z'
labels:
  - enhancement
  - needs-maintainer-ok
  - mqtt
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3620000
workflow_history:
  - at: '2026-12-29T19:37:39Z'
    from: To Do
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub issue https://github.com/rvdbreemen/OTGW-firmware/issues/737 (MrBambix, 2026-12-21): external automation cannot reliably tell whether the override state changed since its last confirmed command. Reported on firmware commit 23d7cb56b5e0be81ed07225400b8394f4e1df1ae: MQTT event reports use QoS 0, no persistent buffering and no unique event sequence number, so events can be lost during a disconnect or when publishing is unavailable. A Home Assistant controller can confirm an override through TT and the PIC response but cannot detect every later change; this complicates override ownership tracking, scheduled setpoint updates and recovery after an interruption. Suggested by the reporter: a gateway-side monotonic change counter that increments on every relevant override or gateway-mode change independent of MQTT publish success, plus a boot identifier, and a status query that returns counter, boot id, current override state and current gateway mode. He asks whether this fits the architecture or whether a mechanism already exists. Not answered on GitHub yet: the maintainer decides scope first (label needs-maintainer-ok). To check before a plan: what the 2.x firmware already publishes for override and gateway mode (retained topics, REST), whether a boot identifier exists in device info, and the cost of a counter in the OT engine.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Maintainer decision recorded in the notes: accept, decline or reshape the request, with the reason
- [ ] #2 Reply to the issue drafted for the maintainer, based on what 2.x already exposes (retained topics, REST, device info boot data), checked in code with file and line
- [ ] #3 If accepted: a plan with ADR check, REST and MQTT contract change, host tests red then green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22: MrBambix offers a small pull request (issuecomment-7941247091 and the comment of 07:23:59Z): a separate control change counter, a boot identifier and a read-only REST status endpoint with regression tests; no change to SAT or OpenTherm control. Checked on origin/dev 9ff40aad4: GET /api/v2/otgw/overrides exists (restAPI.ino:1020, ADR-118), device info has bootcount (restAPI.ino:3872), otOverrideSeq (OTGW-Core.ino:6026) counts noted commands only; no change counter is exposed. The question whether the pull request is welcome is with Robert (DM 1584836104345882656), advice: yes, design in the issue first, not for 2.0.0. No reply posted.

2026-12-22 otgw-docs: question 28 = A (Robert, DM 1584849175760080969). Reply posted on GitHub #737, https://github.com/rvdbreemen/OTGW-firmware/issues/737#issuecomment-7943224044 (2026-12-22T08:25:54Z): a small pull request is welcome, not for 2.0.0, short design in the issue first, extend the existing endpoint, OpenTherm and SAT control unchanged, red tests required. Stays To Do, milestone 2.1.0.

2026-12-22 otgw-docs: AC1: the maintainer decision is accept, reshaped: a small pull request is welcome, not for 2.0.0, design in the issue first, extend the existing endpoint, no change to OpenTherm or SAT control (Robert, question 28 = A, DM 1584849175760080969; reply on #737, issuecomment-7943224044).

2026-12-23: GitHub #737. MrBambix posted the design on 2026-12-22 08:34 UTC. Our answer of 2026-12-23 asks for three improvements (count before the value filter, an observation point for port 25238, a random id per boot instead of bootcount) and for the OT-Direct case: https://github.com/rvdbreemen/OTGW-firmware/issues/737#issuecomment-7984233422 . A small pull request is welcome for after 2.0.0; we wait for the reporter.

2026-12-24: MrBambix posted the revised design for GitHub #737 on 23 Dec 08:08 UTC (https://github.com/rvdbreemen/OTGW-firmware/issues/737#issuecomment-7984946419). It accepts all four points. otgw-architect checks it, then we answer in the issue.

2026-12-24: otgw-architect checked the revised design: it fits after four changes (OTGW-field-data/_comms/gh737_review_architect_2026-12-24.md).

2026-12-24: the answer is posted on #737 at 08:35 UTC (https://github.com/rvdbreemen/OTGW-firmware/issues/737#issuecomment-8026752471): the design fits after four changes, a draft pull request is welcome for a release after 2.0.0.

2026-12-25: a draft pull request for this request is open, https://github.com/rvdbreemen/OTGW-firmware/pull/750. TASK-3852 is its review.

Robert, interactive in the coordinator session, 2026-12-27, 08:50, to the question when to merge PR #750 (code good, 4 test conflicts, extra RAM while 16 B is left, not built and not on a bench): "Toch in 2.0.0". The option said: it can go with RC5, but needs the conflicts solved, room in RAM, a build and a bench run. This replaces his earlier "not for 2.0.0". Milestone 2.1.0 to 2.0.0, with TASK-3852. The replies on issue #737 still say that it comes after 2.0.0.

Robert, interactive in the coordinator session, 2026-12-27, 08:57, on PR #750 and the memory it needs: "Onderzoek wat P750 zo enorm veel geheugen kost voordat je überhaupt de volgende stap met Mersie doet leg mij dat uit en geef mij alternatieve hoe dit kunnen oplossen". So nothing is merged now: first the explanation of the memory cost and the alternatives go to Robert. See TASK-3852.

2026-12-29 triage: GitHub issue #737 was closed by the coordinator as fixed in v2.0.0 by PR #750 (boot_id + control_revision on GET /api/v2/otgw/overrides, TASK-3852 Done). This task (change counter + boot id) is superseded and flagged for closing; not moved to 2.0.1.

2026-12-29 otgw-docs: closed as superseded by TASK-3852 (Done, milestone 2.0.0): boot_id and control_revision are on GET /api/v2/otgw/overrides (PR #750). GitHub #737 was closed by the coordinator as fixed in v2.0.0 with that change; this task's change counter plan is no longer needed. Unchecked AC2 (reply draft) and AC3 (plan) are left unchecked on purpose.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-29 as superseded: GitHub #737 fixed in v2.0.0 by PR #750 (boot_id + control_revision on GET /api/v2/otgw/overrides, TASK-3852 Done). No work needed in 2.0.1; not part of the 2.0.1 queue.
<!-- SECTION:FINAL_SUMMARY:END -->
