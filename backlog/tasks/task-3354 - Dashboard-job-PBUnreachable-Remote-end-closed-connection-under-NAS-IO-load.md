---
id: TASK-3354
title: 'Dashboard job: PBUnreachable (Remote end closed connection) under NAS IO load'
status: To Do
assignee: []
created_date: '2026-12-10T06:25:13Z'
updated_date: '2026-12-10T21:01:05Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Added 2026-12-10 from the 0.9.2 deploy watch (dashboard docs/HANDOFF.md section 31): 54 of the last 100 job runs failed before the 0.9.2 deploy and 53 of 100 after it, almost all PBUnreachable (PocketBase closes the connection), plus one 429 Too Many Requests at 19:27Z that also failed the 15 minute aggregate run of that cycle. Same error class on 0.9.1 before the deploy (four in a row, 404 to 606 s each), so it is not a regression of 0.9.2. NAS at the time: 7.6 GiB RAM, 0.17 GiB free, 1.6 GiB swap in use, load1 about 6 that is I/O wait (57 %); largest resident sets Syncthing 1.66 GiB and PocketBase 0.78 GiB. PBClient does not retry a closed connection or a 429, so a failed request throws away the whole run (all-or-nothing commit). This is the retry/backoff option of AC #2: nothing decided yet; AC #1 (root cause, PocketBase side or NAS IO) still open, the memory pressure numbers above are evidence for the NAS side, not proof.
<!-- SECTION:NOTES:END -->
