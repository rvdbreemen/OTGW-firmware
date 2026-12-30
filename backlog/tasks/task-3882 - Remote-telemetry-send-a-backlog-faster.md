---
id: TASK-3882
title: 'Remote telemetry: send a backlog faster'
status: To Do
assignee: []
created_date: '2026-12-26T07:32:20Z'
updated_date: '2026-12-29T23:26:24Z'
field_updated_at:
  content: '2026-12-29T23:26:24.257Z'
labels:
  - telemetry
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3838000
workflow_history:
  - at: '2026-12-26T07:32:23Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A backlog of remote telemetry is sent faster. The numbers and the evidence are in the notes of TASK-3516.

1. A backlog does not shrink under a high load. On the bench on 2026-12-26 with 2.0.0-beta.923 on an Original OTGW with an S3 module and PSRAM 18.57 records a minute were stored while 18.77 a minute came in. Every record opened its own TLS connection (558 new, 0 reused); an upload took 2.3 s (median). On a reused connection an upload took 0.08 to 0.19 s. Order of the work: first larger records, then several records in one request, which also needs a change on the server.
2. The wait before the next attempt looks at the free room in the buffer.
3. Before a planned restart the gateway sends what is still waiting.

Two parts of this task are now tasks of their own, both before RC3: the loss of records during a hanging upload (TASK-3890) and keeping a record until it is shown to be stored (TASK-3893).

Decisions of Robert:
- interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator: "Een taak, na RC3 (Aanbevolen)";
- typed in the coordinator session, 2026-12-26 11:42: "3. JA." The question was, as passed on by the coordinator: the loss during a hanging upload before RC3, the rest in 2.0.1.

ADR-353 sets the retry times and the limit of the catch-up; a change of those needs an ADR.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The notes say why every record opened a new TLS connection on 2026-12-26, shown by a measurement or a log
- [ ] #2 Bench, the same load as on 2026-12-26 with 56 or more records waiting: at least 24 records a minute are stored, the figure of TASK-3516 #10, and the backlog shrinks; the figures are in the build ledger
- [ ] #3 The wait before the next attempt depends on the free room in the buffer. Host test
- [ ] #4 Before a planned restart the gateway sends waiting records, within a time limit that is written down. Host test for the limit, bench for the sending
- [ ] #5 The record that got HTTP 400 in the failure of 2026-12-26 is explained, or the notes say why that is not possible any more
- [ ] #6 Free memory and largest block during the catch-up, and static RAM and image size, are measured against the build before it; python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". Criterion 10 of TASK-3516, which stays in 2.0.0, needs this repair.

2026-12-26 otgw-docs, on the answers of Robert of 11:42 and 11:53: the criteria on the loss during a hanging upload (the old #1 and #4) moved word for word to TASK-3890. A refused record and an HTTP 200 without an id are TASK-3893. New here: the wait and the planned restart.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
