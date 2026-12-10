---
id: TASK-3354
title: 'Dashboard job: PBUnreachable (Remote end closed connection) under NAS IO load'
status: To Do
assignee: []
created_date: '2026-12-10T06:25:13Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1259000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Since 2026-12-09 04:03Z the dashboard job fails intermittently with PBUnreachable: Remote end closed connection without response, while the NAS shows load 6.5 to 7.2 and 67 % iowait (syncthing is the biggest process, 0.2 GB RAM free). Task only, no fix decided. Options to weigh: retry with backoff per request inside a run, smaller pages in list_all, run the job when the NAS is quiet. The load itself is a NAS matter (coordinator and Robert).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Root cause of the closed connections named (PocketBase side or NAS IO), with evidence
- [ ] #2 Decision recorded: retry/backoff, page size, or leave to the NAS fix
<!-- AC:END -->
