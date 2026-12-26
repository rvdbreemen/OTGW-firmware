---
id: TASK-2038
title: >-
  WiFi supervisor: count app-level progress (REST response / MQTT ack) under a
  starved heap; the ICMP probe alone is a link check
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-11-19T00:54:00Z'
updated_date: '2026-12-26T02:28:58Z'
field_updated_at:
  status: '2026-12-26T02:28:58.312Z'
  assignee: '2026-12-24T18:37:58.294Z'
  content: '2026-12-26T02:28:58.312Z'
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
  - at: '2026-12-26T02:28:58Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-2026 (option B, coordinator 2026-11-19). The dead-link supervisor (networkStuff.ino) probes the gateway with an ICMP echo through an lwIP raw pcb (platform_esp32.h:676-705): it proves WiFi association, the driver, lwIP IP/ICMP and the AP, not a TCP round trip through async_tcp, the web server or MQTT. Run 3 of TASK-2026 (.63, 381+b06eeff, 2026-11-19, heap held starved 30 min): REST and telnet unreachable the whole time, yet probes were answered in between (the streak was cut by answered probes and by AP re-associations, wifi_outages 7). ADR-258 + ADR-261 (option C) recover the 'lwIP starved' case; a unit whose network stack answers while the app is starved ('stack alive, app starved') is not covered. Idea: while the heap is starved, count a decision point as dead when no app-level progress happened within the window (no completed REST response, no MQTT publish acknowledgement), ignoring an ICMP answer. Risk: a false restart of a quiet but healthy unit (no REST clients, MQTT off), so the starved-heap condition must be a hard gate and a unit with MQTT off and no REST traffic needs a defined answer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A reproduction on the host state machine where ICMP answers but no app progress happens under a starved heap: no action on the current code (red)
- [x] #2 A decision recorded (ADR amending ADR-258/ADR-261) on what counts as app-level progress and how a quiet healthy unit is protected against a false restart
- [x] #3 Fix with the same reproduction green, and a scenario with a quiet healthy unit (MQTT off, no REST) that never restarts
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

otgw-dev, 2026-12-24, beta.862. What the code does (ADR-330, WiFi only): with the largest free block under 4 KB, an armed check and a web request in the last 120 s, a minute counts as dead when nothing was handled in the last 120 s, also when the router answers ping. After 8 such minutes a reconnect, after 8 more a restart with the reason "WiFi: app starved, no progress", at most 3 restarts.

What counts as handled: a web request that held a REST slot and whose answer was finished, not failed and not cut off by the 5 s ACK timeout; an MQTT message that came in; a byte on port 25238. "MQTT connected" does not count.

What does not count, or counts on the safe side: a refusal sent before the request holds a slot gives no stamp (under 4 KB that one is a closed connection without an answer). A browser that gives up after the last byte was handed to TCP, but before the 5 s timeout, still counts as answered.

Not on the cable. ADR-364 point 2 says that the rules are the same there. On the cable the first step is a reset of the network chip. That frees no memory, the router then answers, and the count starts again, so the restart would never come. The coordinator chose WiFi only at 16:31 on 2026-12-24; the cable gets its own rule in ADR-399, a restart after 8 minutes, which is built after this one.

TASK-2916, which ADR-330 names as "first", has not landed. It is another path.

Static RAM: 5 B expected (one time stamp, one flag; alignment may add to it), from reading; the build has to measure it. The mark of a connection that timed out sits in the receive timeout of that connection, so it needs no RAM of ours.

The build number 862 is filled in in the documents.

Second read by otgw-architect: two repairs. (1) What this rule counted or did is undone at the first check without a waiting request: the count and the "reconnect was done" flag go back, so one lost ping of a gateway that is quiet by then is not the eighth. This also covers a reconnect that the old rules would have held back. (2) Each connection carries its own mark for the 5 s ACK timeout.

Red on older code, 2026-12-24. On the version before the second read 4 of 16 tests are red: the three tests for a false restart and the one with two connections that time out together. On the code without TASK-2038 7 of 15 are red. Five show the fault itself: no reconnect came. The other two (a page that closes before the eighth check, and after the reconnect) are red only because their starting situation can not occur on that code, so they are no proof.

Bench: with the memory held, write down whether web requests still reach processAPI(). If they do not, that run does not prove this task. Request: OTGW-field-data/_comms/bench-request-862-2038.md.

A board that can hang after a software restart (restartNeedsPowerCut()) only reconnects here, it never restarts. test_diyless_no_restart_3709 counts every place that can restart the firmware and went red on the new one. The count is raised together with a test that shows the behaviour and a wrong variant that takes the question away.

Test runs, 2026-12-24, laptop, 19 files that name the changed files or functions. First round 17 green and 2 red, 3 tests: two were mistakes in the new test itself (it read a forward declaration instead of the function, and a wrong variant took away only one of the two guards for the cable), the third was the restart count above. After the repair of the tests both files are green: test_app_starved_2038 32 tests, test_diyless_no_restart_3709 30 tests. The firmware code did not change between the rounds. evaluate.py --quick: 0 failed. Not done: no build, nothing on a unit, and how AsyncTCP and lwIP behave with a largest block under 4 KB is not tested.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: 76784f121, made as 2.0.0-beta.862.

2026-12-25, otgw-dev, beta.927. ADR-403: a gateway almost without memory that no longer answers its web page connects to WiFi again or restarts only when it cannot send values over MQTT either. A web request that is refused for lack of memory now counts as a request. Host tests: test_page_and_mqtt_dead_2038.py 14 green, test_app_starved_2038.py 32 green. test_ha_discovery_json.py  green: this test builds the changed function too and did not compile any more; it now takes the limit of the MQTT library from platformio.ini. On beta.883 the first file has 23 failures, all by assertion, no error. This follows from the bench run on beta.883: 0 of 90 requests were answered, and the gateway saw no request at all. Size, from one measuring build of these seven changes together, directly on beta.895+ede7828, on 2026-12-25 (never flashed): image 2364160 B against 2361392 B (+2768 B), static RAM 224292 B against 224280 B (+12 B). This task: 8 B of static RAM (webRefusedMs, webRefusedSeen) and about 190 B of the image. The figure per task is an estimate from function sizes and texts, not a measurement. Not shown on the bench with this code. No tick in this note.

Robert, 2026-12-25, interactive in the coordinator session, on when the gateway restarts for a dead web page: "Pagina én MQTT kapot (Recommended)". A refused web request counts only when MQTT is off, not connected or has no room to send; an incoming MQTT message in the last 2 minutes still prevents the restart. The same holds on the cable. On how far this rule reaches: "Voor elk onbeantwoord verzoek (Recommended)", so for every web request that gets no answer. On dev in 21446d7c6 (beta.927).

Bench of 2026-12-25 on an Original OTGW with an S3 module, 2.0.0-beta.883+240132f, before the change of beta.927. With the memory held and nobody asking for a page: no restart in 30 minutes, PASS. With requests: not shown, no pass and no fail; 0 of 90 requests were answered and there was no restart in 30 minutes, because the requests were refused before processAPI() (hd_parse_refused 70). Evidence: OTGW-field-data/bench-63/883/r2038_A.out, r2038_B.out, window_trial1.out, window_trial2.out and window3.out.

Does the heating go on with the memory held (3.9 to 6.6 kB free, largest block 1460 to 3060 B, 30 minutes per run, same unit and build)? Run F, frost guard of SAT with the real PIC and the room temperature over MQTT every minute: the PIC answered every CS=, at most 30.0 s apart while the guard was on; 8 of 10 room changes reached the PIC within 3.4 s, 1 after 63.4 s, 1 did not (MQTT was down). Run S, the SAT regulator in simulation: 60 control ticks, 30.0 s apart. In both runs 0 of 60 web requests were answered, there was no restart and the settings were equal afterwards. MQTT came back each time right after the access point dropped the unit and it joined again, not by the dead-link check. Not shown: the chain from the SAT regulator to a boiler. Evidence: OTGW-field-data/bench-63/883/satpress_criteria.md, satpress_F.out and satpress_S.out.

2026-12-26 otgw-docs, evidence opened and read. On dev in 76784f121 and 21446d7c6. #1: tests/test_app_starved_2038.py on the code before the change, 7 of 15 red, five of them because no reconnect came (note of 2026-12-24). For the second part (ADR-403): tests/test_page_and_mqtt_dead_2038.py on the code of beta.883, 23 failures by assertion (OTGW-field-data/_comms/rc3-net-20261225/results/r1, old2038c).

#2: ADR-330 and ADR-403, both Accepted.

#3: the two files are green, 32 and 14 tests (OTGW-field-data/_comms/rc3-net-20261225/results/r1). The quiet gateway: test_a_quiet_gateway_with_mqtt_off_is_left_alone_while_the_router_answers and test_no_request_no_judgement.

Not shown on a unit: the bench run on beta.883 did not reach the situation. So In Review.
<!-- SECTION:NOTES:END -->
