---
id: TASK-3359
title: >-
  Remote telemetry codec: a SAT tick or debug line stamped earlier than the
  previous time puts u64 max on the wire (satEncode and dbgLineHead delta
  wraps); clamp the delta, find why the tick time can precede t0
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T06:52:07Z'
updated_date: '2026-12-10T06:53:43Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1307000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field proof (dashboard-builder, read-only, unit label qtoe): batch 2026-12-09 23:05:12Z, one SAT tick in 2500 batches is stamped 1 ms before the record t0; its delta went on the wire as u64 max and the dashboard job died on it from 23:06:26Z (dashboard side fixed by dashboard-builder). Code at origin/dev a16d81378: RemoteTelemetryCodec.h:281 satEncode out.leb((uint64_t)(t - st.prevT)) and :327 dbgLineHead out.leb((uint64_t)(tUs - st.prevUs)) wrap to 2^64-1 when the time is before the previous time; the event path at :498 clamps with d > 0 ? d : 0; the OT section mixOtSection :399/:401 writes firstMs - t0Ms and must be checked against the TASK-2901 fix. Hypotheses for the cause (not yet reproduced): RemoteTelemetryDevice.h:597-598 reads tMs before the lock and another task can close and reopen the record with a later t0 (:1316, :1347, :1518, :1709) before the tick is appended; a BOL prefix stamped recBolUs (:530) before begin() but processed after; gettimeofday stepping back after an SNTP sync.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red-first host test calls the real encoder (satEncode and dbgLineHead) with t earlier than prevT and decodes it back: old code puts u64 max on the wire, fix gives 0
- [ ] #2 satEncode and dbgLineHead clamp the delta at 0 like the event path (RemoteTelemetryCodec.h:498); the decoders (dashboard decode.py, tools/remote-telemetry) still read old and new records
- [ ] #3 OT section path (mixOtSection :399/:401) checked: it is the one TASK-2901 fixed, or the gap is named
- [ ] #4 Root cause of a tick time earlier than t0 reproduced and fixed, or named as not reproducible with the evidence checked
- [ ] #5 python scripts/run_tests.py for the touched tests and python evaluate.py --quick show no new FAIL; bench-tester check of a build with the fix
<!-- AC:END -->
