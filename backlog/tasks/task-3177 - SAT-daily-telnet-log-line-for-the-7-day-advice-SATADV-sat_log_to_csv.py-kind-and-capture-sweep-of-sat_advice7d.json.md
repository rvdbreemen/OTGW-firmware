---
id: TASK-3177
title: >-
  SAT: daily telnet log line for the 7-day advice (SATADV), sat_log_to_csv.py
  kind and capture sweep of /sat_advice7d.json
status: Done
assignee:
  - '@otgw-poc-dev'
created_date: '2026-11-29T09:28:00Z'
updated_date: '2026-12-22T06:42:32Z'
labels:
  - should-have
milestone: 2.0.0
dependencies: []
ordinal: 1211000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, #dev-sat-mqtt 1576529927514103920 (verbatim, relayed by the coordinator 10:30): 'Yes add daily log lines in next build for the advice.' Split out of TASK-3173 so it can ship in the build right after the one in preparation; independent of B2 and of the rename (entries 566, 568). Today the advice of TASK-3163 (ADR-310) is visible only over MQTT and REST: no telnet line, and /sat_advice7d.json is not in SWEEP_FILES of scripts/otgw_capture.py (:3335-3339 at 95ee1fc3c), and sat_log_to_csv.py KINDS (:22) has no advice kind. Line (telnet debug only, never Serial; PSTR/F, no String, ADR-180): SATADV ev=boot|day date=YYYY-MM-DD state=ok|insufficient|no_date sample_days=N estimated=x.xx|na hours=N daily=v0,..,v6 method=mean. ev=boot once after satAdviceRestore() (SATcontrol.ino:7376 at 95ee1fc3c) with the restored state; ev=day once per local day, at the first loop pass after local midnight, also on a day without counted hours. Fields come from what the store already holds (SatAdvice, SATcurveTune.h:172-186): hours = sum of slot counts, daily = per-day weighted mean or na. Median correction is NOT in the 3163 store and is not logged here (TASK-3173 adds it). Field names use the TASK-3173 names (sample_days, estimated) so the csv columns stay; method=mean marks today's meaning (median of daily weighted means); TASK-3173 changes it to method=median and keeps this line instead of adding a second daily line. No MQTT or REST change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 SATADV line emitted once after the boot restore (ev=boot) and once per local day (ev=day, also without counted hours); never more than 1 ev=day per local day and 1 ev=boot per boot; a host test on the REAL format function (cut from SATcontrol.ino, not a re-implementation) checks the exact text for ok, insufficient and no_date, red before the change, green after
- [ ] #2 No String; format string in PROGMEM (PSTR/F); telnet debug only, nothing written to Serial; python evaluate.py --quick shows no new FAIL
- [ ] #3 scripts/sat_log_to_csv.py KINDS contains SATADV (not clashing with SATADVD/SATADVS/SATADVE/SATADVX of TASK-3173); a captured telnet log with SATADV lines converts to csv rows with every field; host test red without the kind, green with it
- [ ] #4 scripts/otgw_capture.py SWEEP_FILES includes /sat_advice7d.json; host test on the list red without, green with
- [ ] #5 DRAM and flash delta reported from the esp32-combo build against the previous HEAD; new static state at most 8 B (last logged local day plus a boot flag)
- [ ] #6 Bench on a unit (bench-tester): after OTA the telnet log shows exactly one SATADV ev=boot line whose state/sample_days/estimated equal REST curve_tune.advice_7d; the ev=day line is checked by the host test (a bench cannot wait for midnight unless the window spans it)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 03:2x otgw-dev: the old lane (lane/task-3177-satadv, worktree wt-3177, 2 commits 9b93bb8ce daily SATADV telnet line and 11f46dd36 mark a SATADV day only when its line was printed, from 2 Dec on a banner of that day) is archived and the worktree and branch are removed. Patches: D:/Users/Robert/Documents/GitHub/RvdB/OTGW-field-data/_archive/task-3177-satadv/0001-SAT-TASK-3177-daily-SATADV-telnet-line-for-the-7-day.patch (56039 B) and 0002-SAT-TASK-3177-mark-a-SATADV-day-only-when-its-line-w.patch (42277 B); git bundle of the same commits: OTGW-field-data/_archive/lane_task-3177-satadv-20261205.bundle. State when archived: 14 host tests red/green per the commit notes; build size (AC5) and the bench boot line (AC6) NOT verified. The task goes back in the normal queue for otgw-dev (coordinator 01:45): rebase (git am --3way the patches), fresh bump, build, bench.

2026-12-05 otgw-docs: milestone set to 2.0.0 as should-have, NOT a stable blocker. Robert, interactive, after 09:08 (relayed by the coordinator), option chosen verbatim: "Ja, naar 2.0.0 als should-have (Recommended)".

Closed without being built. The first request was Robert's, #dev-sat-mqtt 1576529927514103920: 'Yes add daily log lines in next build for the advice.' His later decision, register entry 675, removes the 7-day advice itself; ADR-352 (Accepted) records it and TASK-3483 carried it out. There is nothing left to log.

Check at the source: git grep -nE 'advice_7d|sat_advice7d|SATADV' over src and scripts gives no hit (exit code 1) on 35c76280a.

Superseded AC1: TASK-3483 | the SATADV line has nothing to report, the advice store is removed

Superseded AC2: TASK-3483 | no format string is added, because there is no log line

Superseded AC3: TASK-3483 | no SATADV lines exist, so the csv tool needs no kind for them

Superseded AC4: TASK-3483 | the firmware no longer writes /sat_advice7d.json, so there is no file to collect

Superseded AC5: TASK-3483 | nothing is added to the firmware, so there is no size to measure

Superseded AC6: TASK-3483 | no boot line exists and REST has no advice_7d to compare it with
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Not built. The 7-day curve advice that this log line would report was removed by TASK-3483 (register entry 675, ADR-352), which replaces the earlier request for the line. All 6 criteria are superseded by TASK-3483, one line per criterion in the notes. The patches of the old lane stay in the local archive. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
