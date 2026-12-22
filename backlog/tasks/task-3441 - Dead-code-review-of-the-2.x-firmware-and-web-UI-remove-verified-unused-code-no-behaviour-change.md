---
id: TASK-3441
title: >-
  Dead-code review of the 2.x firmware and web UI: remove verified unused code,
  no behaviour change
status: To Do
assignee: []
created_date: '2026-12-14T21:31:59Z'
updated_date: '2026-12-22T12:10:00Z'
labels:
  - deadcode
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1369000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-12 19:20 (typed): 'Do a deadcode review and fix that'. Scope: src/OTGW-firmware C/C++ sources and headers and the v2 web UI (JS, CSS, HTML ids, i18n keys) at origin/dev 4b722b3ba; excludes src/libraries, vendored web libraries, generated files, safeboot, and symbols already removed on lane/sat-ctl by TASK-3148. Method: finders per area with grep evidence, an independent verifier tries to refute each finding, fixers remove only confirmed zero-reference code on local lanes, a reviewer checks every diff. Platform-conditional branches and anything under a binding ADR are reported, not removed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every removed symbol or block has recorded zero-reference evidence across all spellings, macros, string keys and tests; an independent second reader cannot refute it.
- [ ] #2 Focused host tests pass and python evaluate.py --quick has no new FAIL; report counts in the final summary.
- [ ] #3 The esp32-combo build passes and binary size before/after is reported.
- [ ] #4 The bench-tester flashes the build and confirms boot, health, and unchanged SAT/MQTT/REST smoke checks.
- [ ] #5 List each finding not removed and why (high risk, platform-conditional, binding ADR, or no conclusive evidence).
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Map all eight component lanes and identify the substantive deletions. 2. Wait for independent second-reader reviews; exclude any refuted, high-risk, platform-conditional, or binding-ADR deletion. 3. Consolidate only accepted patches onto this canonical lane and remove duplicated component worktrees after preserving their changes. 4. Run focused host tests and python evaluate.py --quick. 5. Announce and build esp32-combo under the machine-wide lock, then request bench-tester smoke validation. 6. Record evidence and land the candidate on dev only after all gates.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Initial map: eight dead-code component lanes are candidate slices of this single review; each is one no-task commit with shared beta.630 banner churn. Independent reviewer checks are in progress. Original untracked TASK-3437 draft is being replaced by canonical CLI-created TASK-3441 to avoid task ID and commit-helper ambiguity.

Independent second-reader review (DeadCodeUiSatReview): SAT helper satGetHeatingSystemName is explicitly parked by archived TASK-452 and stays; scripts/fix_satcycles.py is retained for migration audit trail by archived TASK-309 and stays; scripts/webui_launcher.py is a reusable direct-connection CLI with secure-context consumers, so its deletion is refuted. Retain the full deadcode-scripts lane pending a filtered patch; report documentation/history-only references separately. Reviewer found no runtime/build consumer for the remaining reviewed deletions, but noted historical references to SAT constants and the stale threshold; these require cleanup or explicit non-consumer evidence before claiming zero references.

Archived uncommitted duplicate draft TASK-3437 after preserving its original request, baseline and scope in this canonical task.

Independent second-reader review (DeadCodeCoreReview): retain OTValueType because archived TASK-1056 explicitly says KEEP and current manuals/C4 guides still name it; retain I2CSCL/I2CSDA compatibility aliases because the header promises downstream/user-fork compatibility and PINOUT.md documents them. Core timer-alias deletions leave stale contributor guides; reconcile first. MQTT removals leave stale C4 API entries for HA flags and MqttJsonWriter::writeRamN; reconcile first. REST and telemetry deletions had no active callsites/dispatch loss found; ADR judge was clean, but tests/build/bench remain unrun. Review coverage is now complete across all eight candidate lanes; no candidate has passed the task's full host/evaluate/build/bench gates yet.

2026-12-15 DeadCodeLaneReview follow-up, checked against source. The claimed P1 `haIconStr()` compile blocker is refuted in `lane/deadcode-mqtt`: `MQTTHaDiscovery.cpp:2185-2224` has no cases for `current_ac` or `thermometer_lines`, and exact-name search found no occurrences in that file. Do not restore those enum members on that claim alone; continue the full reference audit.

The other retention findings are corroborated: TASK-1056 explicitly keeps `OTValueType`, which current manual/C4 guides still name; current `OTGW-firmware.h:52-53` promises `I2CSCL`/`I2CSDA` compatibility aliases; archived TASK-452 parks `satGetHeatingSystemName`; ADR-327 permits browser geolocation on localhost secure context, and TASK-309 retains `fix_satcycles.py` for migration history. `webui_launcher.py` and the scripts lane remain outside TASK-3441 scope. Review-only findings are not test/build/bench evidence; no deadcode lane is eligible to land yet.

2026-12-15 reviewer correction: DeadCodeLaneReview withdrew its MQTT P1 after branch-specific inspection confirmed the `haIconStr()` cases were deleted with the enum members and there are no remaining references in `lane/deadcode-mqtt`. The MQTT lane is not blocked by that compile-error claim; its stale C4 entries for removed HA flags and `MqttJsonWriter::writeRamN` still need reconciliation before claiming a complete dead-code sweep.

2026-12-22: this task file existed only in a local lane and is brought to dev unchanged by the agentic setup review (TASK-3684), so that it cannot get lost and its number stays taken. The code and evidence are still on the local branch lane/deadcode and the eight lane/deadcode-* branches; the status above is the one of that lane and was not checked against dev.

2026-12-22, status checked against dev and set to To Do. No commit of this task is on origin/dev; the candidates are local branches (lane/deadcode and lane/deadcode-mqtt, -webjs, -telemetry, -rest, -sat, -core, -webcss, -scripts), their worktrees were removed on 2026-12-22. Count of the removed lines that are still on dev, same file and same text: mqtt 10 of 78, webjs 10 of 78, telemetry 3 of 71, rest 18 of 86, sat 25 of 93, core 106 of 174, webcss 72 of 140, scripts 450 of 450. The rest of those lines is gone from dev or changed (version banners are in the count), so review again against dev before any of it is used. The reviewers' KEEP decisions above still hold.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
