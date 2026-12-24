---
id: TASK-3221
title: >-
  GitHub #709: SAT control setpoint stays at 72.6 C while SAT sends lower CS
  values (Intergas, beta.218)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T15:35:00Z'
updated_date: '2026-12-24T09:23:34Z'
field_updated_at:
  content: '2026-12-24T09:23:34.488Z'
  status: '2026-12-24T09:23:34.488Z'
labels:
  - github
  - bug
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1225000
workflow_history:
  - at: '2026-12-24T09:23:32Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-24T09:23:34Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
https://github.com/rvdbreemen/OTGW-firmware/issues/709 by JacobLotz. Field data on beta.218 (before the PWM and fail-safe changes): chSet stays 72.6 from 18:05 to 21:33 while SAT final_setpoint is 10 and pid_output 22.6; CS= is acknowledged, flow 55-74 C with the room at 18.3-18.5 C. The reporter attached a recording (.bin renamed .txt) and a log excerpt. Needs: read the recording, check against beta.522 (SAT behaviour is Sergeant D's, so any change goes through the SAT rules). First ask the reporter for a capture on beta.522.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The analysis of GitHub #709 is written down in this task.
- [x] #2 The reply on GitHub #709 is posted; its link is in the notes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 18:2x: recording decoded (beta.218+43f24ee, boot 7, 204.3 s, 1961 records): CS= 28.6 then 10.0 every 5 s all acked, CH=0 at 41 s, flame off 5 s later; no MsgID 1 frame in any direction; no frame near 72.6; the 72.6 C episode is NOT in the recording; max flow 60.8. CS 69.2 ack vs final_setpoint 10 in the issue excerpt are 1.3 s apart (PWM OFF, entry 230), nothing stale. H1 (stale graph) not supported, H4 open (thermostat never sends MsgID 1, CS= has no bus effect). Sergeant D entries relied on, all agree: 5, 26, 230, 288, 289, 429, 334, 335, 408. Comment posted on the issue asking for a beta.522 recording, device/info, settings, models and the graph value: https://github.com/rvdbreemen/OTGW-firmware/issues/709#issuecomment-7386339612 . Waiting for the reporter; no code, no SAT change proposal. Next: equipment matrix check (Intergas, thermostat model) before any claim.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Thin evidence, stated plainly: git log origin/dev --grep TASK-3221 finds no code commit and the task file lists no AC. It is a GitHub issue (709) about the SAT control setpoint staying at 72.6 C while SAT sends lower CS values; it waits on a reporter capture, which we do not control. SAT behaviour untouched by this audit.

Robert, interactive 09:16 UTC 2026-12-19: "1. A" — decode the reporter's 2026-12-08 recording (otgw-recording.otgwmix, beta.574), check against Sergeant D's recorded decisions and the equipment matrix, write the analysis here and put a draft reply to Robert; no SAT change. Status note: the label waiting-reporter is stale, the reporter answered on 2026-12-08 (recording, telemetry id, 'The same behavior still seems to exist').

2026-12-19 09:2x (cloud session): blocked here. The attachments (otgw-recording.otgwmix, settings.json, info.json) return 403 through this session's proxy (repo-bound GitHub access), and the remote telemetry dashboard (OTGW_DASH_URL) is a private host not reachable from the cloud. Next: run analyze-capture / dl-remote-telemetry yfhd7szw53 for 2026-12-08 14:00-17:30 UTC from a session on Robert's laptop.

2026-12-22 (otgw-architect) analysis on Robert's order of 2026-12-19 ('1. A'). Correction of the notes above: the task no longer waits for the reporter. JacobLotz answered on 2026-12-08 (recording, telemetry id) and on 2026-12-20 (thermostat: Intergas Comfort Touch; boiler: Intergas Kombi Kompakt HReco 36, named 2026-12-03). Data: the remote telemetry frames of the reporter's session and of six other windows (beta.574), and the graph CSV of the issue (beta.218). The numbers stay local: OTGW-field-data/_comms/gh709_analysis_2026-12-22.md.

Result: SAT's control setpoint does not reach the boiler for long periods. FACT: a PIC gateway only replaces the value in a MsgID 1 write that the thermostat sends (PIC 6.8, other-projects/otgw-6.8/gateway.asm MessageID1), and this thermostat stops sending it for minutes to hours while it still asks for heat. When it does send it, the boiler gets SAT's value. FACT: every stop has the same signature: a last MsgID 1 of exactly 80.00, the CH bit off, then heat requests with the CH bit only. READING, not confirmed: the thermostat switches itself from modulating to on/off control. NOT FOUND: what makes it switch and return.

The boiler keeps the LAST value it received (strong: every burn checked without MsgID 1 peaks near that value, and not near SAT's value of that moment or the thermostat's 80). It goes wrong in both directions: too hot after a high last value, almost no heat after a last value of 10 (SAT's off value). It fits the 72.6 of the issue: chSet in the reporter's CSV climbs from 56.6 to 72.6 in about six minutes and then stays there. There is no frame recording of that evening, so for 2 December it is a fit, not a proof. This replaces two statements of 2026-12-19 (issue comment and TASK-3602): that the thermostat sends MsgID 1 only during its own heat demand, and that the boiler follows its own target.

Equipment matrix, read 2026-12-22 (https://otgw.tclcode.com/matrix.cgi): the Intergas Comfort Touch is listed and sends MsgID 1 as a write in the uploaded logs; the matrix does not show that it can stop. The boiler is listed as Intergas Kombi Kompakt HReco. SAT register: entries 5, 26, 230, 288, 289, 429, 334, 335 and 408 (relied on in the note of 2026-12-03, not re-read today) are about what SAT asks, not about delivery; no conflict claimed and no SAT change proposed. The remedy is TASK-3602; the warning is TASK-3601, public since 2.0.0-beta.694. Not explained: the reporter's remark that the boiler is kept warm. Next: the draft reply for the issue is in the local file, section 5, and needs Robert's yes; then a session on beta.706.

2026-12-24: this task had no criteria; it has two now. Robert, interactive in the coordinator session between 10:18 and 10:19: "Ja, twee eisen (Recommended)". The remedy stays in TASK-3602. AC1 is met by the notes of 2026-12-22 (otgw-architect). AC2: the reply was posted on 2026-12-22, https://github.com/rvdbreemen/OTGW-firmware/issues/709#issuecomment-7943883612 , and a second one, after the answer of the reporter, on 2026-12-24, https://github.com/rvdbreemen/OTGW-firmware/issues/709#issuecomment-8028021353 . Both read back by otgw-docs.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The analysis of GitHub #709 is done and the reporter has the answer. SAT's flow setpoint often does not reach the boiler, because the thermostat stops sending the message that carries it (MsgID 1). The boiler then keeps the last value it received. No code change in this task.

AC1: the analysis is in the notes of 2026-12-22, from the remote telemetry of the reporter (beta.574) and the graph data of the issue (beta.218).
AC2: posted on 2026-12-22, https://github.com/rvdbreemen/OTGW-firmware/issues/709#issuecomment-7943883612 , and a second reply on 2026-12-24, https://github.com/rvdbreemen/OTGW-firmware/issues/709#issuecomment-8028021353 .

Not proven: why the thermostat stops sending the message, and the evening of 2 December itself, of which there is no recording. The issue stays open. The warning on the SAT page is TASK-3601, the remedy is TASK-3602. No waiver.
<!-- SECTION:FINAL_SUMMARY:END -->
