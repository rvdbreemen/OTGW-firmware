---
id: TASK-3216
title: >-
  PocketBase: request logs stop storing the client IP (logs.logIP off) and the
  server README matches the firmware
status: Done
assignee: []
created_date: '2026-12-03T10:25:00Z'
updated_date: '2026-12-05T07:46:00Z'
labels:
  - telemetry
  - docs
  - privacy
dependencies: []
ordinal: 1223000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Repo record of the change the bench-tester applied on the NAS on 2026-12-02 (Robert: A, then 'Nu verwijderen' for the old rows). Adds migration 1764700000_logs_ip_off.js exactly as applied (sha256 18af8dcd...), corrects README: request logs hold no IP; a blocked gateway pauses its upload and keeps its queue, it does not turn its opt-in off; the uid is the TASK-3010 telemetry ID. tools/ and docs only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 1764700000_logs_ip_off.js in tools/remote-telemetry/pocketbase/pb_migrations is byte-identical to the file applied on the NAS (sha256 18af8dcd1353a4e4110d706516195a74659a9c3f207c6c88778cfa2203e1baa7)
- [x] #2 README and the 1763100000 migration comment no longer say request logs hold IP addresses; README names logIP off and the 2026-12-02 purge
- [x] #3 README says a blocked gateway pauses its upload, keeps its queue and retries with a backoff up to 60 min (RemoteTelemetryDevice.h remoteTelemetryBlocked), not that it turns its opt-in off
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 08:5x otgw-docs sweep: NOT closable. AC1: sha256sum of tools/remote-telemetry/pocketbase/pb_migrations/1764700000_logs_ip_off.js on origin/dev is 8790a3dbb3683fba225edd82df7bfa82361e454fb4bf776084a878b18960caa4, the AC quotes 18af8dcd...: they differ (either the AC hash or the file is stale; the NAS file is not readable from here). AC2: 1763100000 comment line 76 is fixed; README names neither logIP nor the purge date found by my grep. AC3: README.md:181 still says the opt-in is off until the user re-enables it.

2026-12-05 08:5x otgw-docs: CORRECTION of my 08:3x note: it came from a worktree that was behind origin/dev (commit ac3de5414 had landed) and from a CRLF checkout. After fetch: git show origin/dev:<migration> | sha256sum = 18af8dcd1353a4e4110d706516195a74659a9c3f207c6c88778cfa2203e1baa7, equal to the AC quote (the working-tree file hashes differently only through CRLF). The NAS file itself is not readable from here: AC1 rests on the hash recorded as the NAS hash.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: blob sha256 on origin/dev = 18af8dcd... as quoted (NAS copy not read from here, CRLF checkout differs locally). AC2: tools/remote-telemetry/pocketbase/README.md:34-35 names logs.logIP off, migration 1764700000, applied 2026-12-02 23:38 and the deletion on 2026-12-02; the 1763100000 comment line 76 is fixed (ac3de5414). AC3: pocketbase/README.md:19-21 says a blocked gateway pauses its upload, keeps its queue and retries with a backoff up to 60 min (remoteTelemetryBlocked, RemoteTelemetryDevice.h:1574). Same fix added to tools/remote-telemetry/README.md:179-182, which still said the opt-in turns off.
<!-- SECTION:FINAL_SUMMARY:END -->
