---
id: TASK-3812
title: A web request hangs when the client uses the same port again within 2 minutes
status: Done
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-24T08:18:38Z'
updated_date: '2026-12-31T00:02:31Z'
field_updated_at:
  status: '2026-12-31T00:02:31.358Z'
  content: '2026-12-31T00:02:31.358Z'
labels:
  - network
  - rest-api
  - bug
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_comms/plan-reused-port_2026-12-24.md
  - OTGW-field-data/_comms/no-answer-12s_2026-12-24.md
  - ADR-394
priority: high
ordinal: 3768000
workflow_history:
  - at: '2026-12-24T08:18:39Z'
    status: To Do
  - at: '2026-12-24T18:37:02Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T10:34:48Z'
    checked: {ac: [1, 2, 3]}
  - at: '2026-12-25T10:35:34Z'
    from: In Progress
    status: In Review
  - at: '2026-12-31T00:02:31Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The gateway closes a web connection first, so its network stack (lwIP) remembers that pair of address and port for 2 x 60 s. When the client opens a new connection from the same port in that time, lwIP answers with a bare ACK and never makes the connection; the client waits until its own time limit. Every other connection in between pushes out the oldest remembered one (at most 16 connections are held), so it happens mostly on a quiet gateway.

Proven on a test OTGW32 without PSRAM on 2026-12-24 with a port chosen on purpose: the same port after 5, 30 and 90 s failed 4 of 4 each time, after 150 s 4 of 4 were good; with 4, 8 or 12 other connections in between 5 of 5 failed each time, with 15 or more 5 of 5 were good; 65 of 65 requests from new ports at the same moments were good. Also seen on beta.787 and beta.797, so it is not new.

Not explained yet: 0 of 3600 failures on the Classic S3 test unit where 3 to 4 were expected, and the 3 s cases on /health.

Way of the repair: ADR-394. A new connection request takes the place of the remembered connection when the conditions of that ADR hold. The first idea, forget the connection after a few seconds, is dropped. Limit: this repairs one proven cause, not every single request without an answer.

RC2 does not wait for this task.

Robert, interactive in the coordinator session, answer received about 09:04 on 2026-12-24: "Ja, in 2.0.0 (Recommended)". The question described the first idea; the method changed after it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 port_memory_test.py is red on beta.823 and green on the repair
- [x] #2 A request from a really new connection is answered
- [x] #3 An old packet does not open a connection, shown by a test
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24, otgw-dev-2: source and host test written on lane/task-3812, on top of 0cc592a32, not committed and not run yet. The way is that of ADR-394. The test compiles the real lwIP source of the framework, so the same packets run with and without the repair. It runs after the full test run of RC3; then otgw-architect reads the source.

2026-12-24, from The Boss (16:28): the 7.1 s without an answer on the OTGW Classic test unit this afternoon fits one unanswered request of the old script, which uses random Windows ports. With only new ports, 240 of 240 requests were answered on beta.855. Not proven, because the port of that request was not recorded.

2026-12-25 otgw-bench-63, unit .63 (Original OTGW with S3 module), 2.0.0-beta.883+240132f, files in OTGW-field-data/bench-63/883/: parts 1, 2 and 3 PASS. 66 of 66 reuses answered, tcp_reopened 0 to 61, no refused syn, MQTT and port 25238 stayed up. File: r3812.out.

Static RAM: Robert, interactive in the coordinator session, 2026-12-25 00:54, on the candidate 2.0.0-beta.883 that uses 64 B more than the baseline of 224184 B: "Ja, 64 bytes erbij (Recommended)". The new baseline is 224248 B; the ceiling of 241843 B stays.

2026-12-25 otgw-bench-tester, unit .76 (OTGW32 without PSRAM), 2.0.0-beta.883+240132f, files in OTGW-field-data/bench-76/2026-12-25/883/. Parts 1, 2 and 3 PASS: 66 of 66 requests on a reused port answered (16, 30 and 20), all new ports answered, MQTT and port 25238 stayed up, no restart. The script wrote FAIL for part 1: a false alarm, its search for "lost" matched the name of the topic sat/ot_link_lost; read by hand in the raw log. Part 4 (report only), repeated with the large page /: 20 of 20 on the same port and 20 of 20 on new ports. Part 5, a client on Linux, was not run.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: d0ad08da7, made as 2.0.0-beta.863.

Evidence per criterion, 2026-12-25 (otgw-dev-2 11:35; the raw output of the bench runs read by otgw-docs). #1: port_memory_test.py on .76, red on 2.0.0-beta.823 (16 of 16 on a port used shortly before got no answer, new ports 16 of 16 good; bench-76/823/port_memory_823.out), green on 2.0.0-beta.883 (0 of 16 without an answer; bench-76/2026-12-25/883/3812/part1.txt), also green on .63 (bench-63/883/r3812_part1.out). #2: on each of the two units 66 of 66 requests on a reused port and 66 of 66 on a new port were answered; host tests test_stock_lwip_does_not_answer_a_new_request and test_the_new_connection_gets_its_whole_answer. #3: host tests on the real lwIP source, test_old_packets_do_not_disturb_the_new_connection, test_every_case_with_the_listener and test_every_condition_is_needed; 9 tests OK on 240132f1c (_evidence/cand-883/result.txt). No old packet was sent to a real gateway.

Correction on the .76 note of 2026-12-25: port 25238 was open and stayed up in parts 2 and 3; part 1 does not cover it. Not tested: a client on Linux (part 5), macOS, iPhone, Android, several devices behind one address, IPv6 on a unit. The repair takes away one proven cause of a request without an answer; it does not promise that all of them are gone.

2026-12-25 11:37, coordinator: to In Review. Every criterion is ticked; the task waits for a field signal of 2.0.0-beta.883.

2026-12-25 otgw-docs: tests/test_tcp_port_reuse_3812.py ran again on dev f1b3f4a09, rc 0. Log: OTGW-field-data/_evidence/task-3812/on_dev_f1b3f4a09.log.

2026-12-31 00:56, Claude-dev-2: all criteria are ticked, with red and green bench runs. In Review only because the coordinator asked on 2026-12-25 to wait for a field signal. The rule in docs/guides/agent-build-and-bench.md asks for a field signal in the place of a missing bench result, and here the bench result exists. Proposal: Done.

2026-12-31 01:01: Done on the word of OMP-Coordinator (2026-12-31 01:01): the criteria are ticked and the bench result exists, so the earlier reason to wait is gone.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A new connection on a port that was just closed is answered at once instead of not at all. In v2.0.2, first public in 2.0.0-beta.883.

#1: port_memory_test.py on an OTGW32: 16 of 16 without an answer on beta.823, 0 of 16 on beta.883; also 0 of 16 on the Original OTGW with an S3 module.
#2: 66 of 66 requests on a reused port and 66 of 66 on a new port were answered, on each of the two units.
#3: host tests on the real lwIP source, tests/test_tcp_port_reuse_3812.py, 9 tests green. No old packet was sent to a real gateway.

Not tested: clients on Linux, macOS, iPhone and Android, several devices behind one address, IPv6 on a unit. This takes away one proven cause of a request without an answer, not every cause.
<!-- SECTION:FINAL_SUMMARY:END -->
