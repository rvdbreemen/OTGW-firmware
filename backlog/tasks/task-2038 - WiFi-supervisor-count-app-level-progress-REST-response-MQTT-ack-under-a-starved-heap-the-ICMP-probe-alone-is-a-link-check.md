---
id: TASK-2038
title: >-
  WiFi supervisor: count app-level progress (REST response / MQTT ack) under a
  starved heap; the ICMP probe alone is a link check
status: In Progress
assignee:
  - '@otgw-dev'
created_date: '2026-11-19T00:54:00Z'
updated_date: '2026-12-24T18:37:58Z'
field_updated_at:
  content: '2026-12-24T08:22:14.467Z'
  status: '2026-12-24T18:37:58.294Z'
  assignee: '2026-12-24T18:37:58.294Z'
labels:
  - wifi
  - watchdog
  - heap
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1045000
workflow_history:
  - at: '2026-12-24T18:37:58Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-2026 (option B, coordinator 2026-11-19). The dead-link supervisor (networkStuff.ino) probes the gateway with an ICMP echo through an lwIP raw pcb (platform_esp32.h:676-705): it proves WiFi association, the driver, lwIP IP/ICMP and the AP, not a TCP round trip through async_tcp, the web server or MQTT. Run 3 of TASK-2026 (.63, 381+b06eeff, 2026-11-19, heap held starved 30 min): REST and telnet unreachable the whole time, yet probes were answered in between (the streak was cut by answered probes and by AP re-associations, wifi_outages 7). ADR-258 + ADR-261 (option C) recover the 'lwIP starved' case; a unit whose network stack answers while the app is starved ('stack alive, app starved') is not covered. Idea: while the heap is starved, count a decision point as dead when no app-level progress happened within the window (no completed REST response, no MQTT publish acknowledgement), ignoring an ICMP answer. Risk: a false restart of a quiet but healthy unit (no REST clients, MQTT off), so the starved-heap condition must be a hard gate and a unit with MQTT off and no REST traffic needs a defined answer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A reproduction on the host state machine where ICMP answers but no app progress happens under a starved heap: no action on the current code (red)
- [ ] #2 A decision recorded (ADR amending ADR-258/ADR-261) on what counts as app-level progress and how a quiet healthy unit is protected against a false restart
- [ ] #3 Fix with the same reproduction green, and a scenario with a quiet healthy unit (MQTT off, no REST) that never restarts
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN (otgw-dev, 2026-12-04 22:3x, plan only, no code, no build). Milestone 2.1.0 (not a 2.0.0 item). STATE TODAY (read, networkStuff.ino): an answered probe resets the dead streak (handleWifiProbeVerdict :767-790: wifiDeadProbes = 0 when the gateway answers); the starved-heap rule (wifiProbeStarvedDead :841-856, ADR-258) counts only probes that could not RUN; ADR-261 keeps the streak over a re-association (wifiLinkProbeOnReconnect). So 'stack alive, app starved' (ICMP answered, heap starved, REST/telnet dead) is never counted: the TASK-2026 run-3 shape. Witnesses today (wifiLanTrafficSeen :738-743) only apply when the gateway is SILENT: MQTT bConnected, restRequestWithin() (g_lastRestRequestMs is stamped when a request REACHES its handler, restAPI.ino:2817, not on a completed response), otgwStreamRxWithin(). DESIGN (to be Proposed as an ADR amending ADR-258/261, never self-accepted): (1) HARD GATE: only when armed AND the heap is starved (platformMaxFreeBlock() < WIFI_STARVED_MAXBLOCK, same predicate as ADR-258) at the decision point; with a healthy heap nothing changes, so a quiet healthy unit (MQTT off, no REST) is never touched by construction. (2) Under that gate an ANSWERED probe counts as dead (wifiDeadProbes++) unless there was app-level progress in the last WIFI_APP_PROGRESS_WINDOW_MS (proposal 120 s): a REST response completed (new stamp set when the response is sent, not at arrival; needs a cheap hook in the response path), or an MQTT publish/ack or inbound message handled (stamp in the MQTT callbacks), or a port 25238 byte (existing). (3) The streak then runs through the existing escalation unchanged (8 in a row, forced reconnect, restart, cap 3 with RTC count). An answered probe with a HEALTHY heap resets the streak as today. (4) A quiet starved unit has no progress by definition and is recovered: it is already unreachable for new work, that is the case to fix; the false-restart risk is limited to 'heap starved for 8 min AND no app progress for 120 s' which the cap bounds to 3 restarts. REPRODUCTION (AC1, red first): there is NO host test for the supervisor today (grep tests: none). Add tests/test_wifi_dead_link_starved_app.py that cuts the real handleWifiProbeVerdict/wifiProbeStarvedDead/wifiLinkProbeTick/wifiLinkProbeOnReconnect from networkStuff.ino (cut by function name, as tests/sat_loop_build.py does for SAT) with stubs for platformMaxFreeBlock, platformGatewayProbe*, millis, getHeapHealth, doRestart, platformWifiForceReconnect, restRequestWithin, otgwStreamRxWithin, state.mqtt. Scenarios on the OLD code: S1 starved heap + gateway answers + no app progress for N probes: RED = no reconnect/restart ever; S2 same with REST progress stamps: no action (stays green both before and after); S3 quiet healthy unit (healthy heap, MQTT off, no REST, answers): never acts, before and after; S4 heap recovers mid-streak: streak resets; S5 cap reached: reconnect only. Mutant: drop the heap gate -> S3 must go red. RISK TO THE PIC COMMAND PATH: none by design (no PIC command, no addCommandToQueue, no ADR-177/242 surface); the touched paths are the WiFi supervisor in networkStuff.ino plus one timestamp store in the REST response path and the MQTT callbacks (loop task vs async_tcp task: same single aligned 32-bit store as g_lastRestRequestMs). Main risk is a false restart of a unit whose heap is starved but still useful; mitigated by the 8-probe streak, the 120 s progress window and the cap of 3. FIX + GATES: implement after the ADR is Accepted by the maintainer; green on the same tests; python evaluate.py --quick; bump with bin/bump-prerelease.sh; build and bench only on the coordinator's slot (bench: the TASK-2026 heap hold 'H' on .63/.61 with ICMP answering, expect reconnect then restart within about 8 min plus window; no unit access by me). OPEN FOR THE MAINTAINER: AC2 needs his Accept of the ADR; progress window value (120 s proposed); whether MQTT-connected alone counts as progress (proposed: no, only a handled message or ack, because a connected socket proves nothing under starvation).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Line correction of the plan (checked with grep on origin/dev 5628a0804): wifiLanTrafficSeen networkStuff.ino:724; handleWifiProbeVerdict :768 (answered probe resets wifiDeadProbes at :782); wifiProbeStarvedDead :843; wifiLinkProbeOnReconnect resets/keeps the streak near :907-920.

2026-12-04 22:3x DECISIONS on the plan (OTGW Coordinator, maintainer-delegated): progress window 120 s OK; 'MQTT connected' alone does NOT count as progress; counts as progress: a completed REST response, a handled MQTT message/ack, a port 25238 byte. The ADR amending ADR-258/261 is written as PROPOSED via adr-kit when the code exists (signer for relate/accept is Robert, never self-accepted). Milestone 2.1.0: does not compete for the 2.0.0 build/bench slots. Plan only so far: no code, no build.

2026-12-07 00:05 otgw-architect: Robert's decision, interactive 2026-12-06 23:41 (option label picked in the question dialog, relayed by the coordinator at 00:03), verbatim: 'A: ja, met guard tegen rustige units'. Drafted ADR-330 (Proposed, amends ADR-258 and ADR-261; acceptance is Robert's). Design: under the starved-heap gate (largest block < 4096 B, check armed) a probe tick with DEMAND (a REST request arrived in the last 120 s) and no PROGRESS (no completed REST response, no handled inbound MQTT message, no port 25238 byte in 120 s) counts as dead even when ICMP answers; under the gate the witness accepts progress only. A unit with no REST request in the window keeps today's ICMP rule, so a quiet unit never restarts. Not covered: MQTT-only units (QoS 0 gives no ack; the client's _lastServerActivity is private in the vendored library, ADR-264), ADR-330 Open Question 1. Test plan in ADR-330 Verification; scenario 1 (quiet unit, 60 min, no action) is written first. AC2 stays open until Robert accepts ADR-330. Order: after TASK-2916 (same loopWifi path; Robert 23:37 'B: alleen in prerelease (Aanbevolen)').

2026-12-10 backlog audit (otgw-docs, read-only check at origin/dev 8c44a9278): back to To Do. No code exists for this task (only the plan and ADR-330, Proposed, Robert decision 'A: ja, met guard tegen rustige units' of 2026-12-06 23:41), nobody is working on it, milestone 2.1.0. In Progress was wrong; the plan and decisions in the notes stay valid.

2026-12-21 (coordinator decision, TASK-3628): ADR-330 is Accepted but not in the code (0 hits for ADR-330 or TASK-2038 in src/OTGW-firmware). The rules of the dead-link check now sit in one block, networkStuff.ino [link-dead-rule:start..end] (linkDeadDecide, linkProbeUnrunnableCountsDead for ADR-258, linkStreakResetsOnReconnect for ADR-261; TASK-3628 U1a, ADR-364 Proposed). When this task is built, ADR-330's rule goes into that same block, so it applies to WiFi and to the wired link at once; test it in tests/test_link_dead_rule_3628.py style with a mutant per rule.

2026-12-24: moved from 2.1.0 to 2.0.0, without a condition. Robert, interactive in the coordinator session, answer received 08:52 on 2026-12-24: "Altijd naar 2.0.0".
<!-- SECTION:NOTES:END -->
