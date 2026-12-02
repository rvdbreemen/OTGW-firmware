---
id: TASK-3177
title: >-
  SAT: daily telnet log line for the 7-day advice (SATADV), sat_log_to_csv.py
  kind and capture sweep of /sat_advice7d.json
status: To Do
assignee:
  - '@otgw-poc-dev'
created_date: '2026-11-29T09:28:00Z'
labels: []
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
