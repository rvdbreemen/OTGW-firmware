---
id: TASK-3268
title: >-
  Skill dl-remote-telemetry: download, decode and chart remote telemetry for one
  unit
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T21:33:00Z'
updated_date: '2026-12-06T22:34:37Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 1249000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Project skill that pulls a time window of remote telemetry for one telemetry id, stores raw + decoded + charts under OTGW-field-data/remote-telemetry, reusing the dashboard decoder and analyze-capture plotting.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Skill refuses invalid ids and never writes outside OTGW-field-data (unit tests)
- [x] #2 Live smoke test on one unit with a 15 minute window produces raw, decoded and chart files
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Built .claude/skills/dl-remote-telemetry (SKILL.md + scripts/dl_telemetry.py) and tests/test_dl_remote_telemetry.py: 15 tests green (python -I tests/test_dl_remote_telemetry.py), including an end-to-end run against a local mock PocketBase serving synthetic dashboard-fixture records (15 records, 120 frames, 15 ticks, 1 seq gap, 3 PNGs, GET only, token not in any output). AC2 NOT met: live smoke on the NAS impossible, dashboard has no units and no PocketBase credential is available; the script refuses cleanly (nothing written). Open source check: trivial glue; decoder reused from OTGW-dashboard, plotting stack matplotlib as in analyze-capture.

AC2 live smoke, 2026-12-04 23:13 (laptop clock), a bench unit (fw beta.545), tier A (dashboard, no PocketBase token available): window 2026-12-04T20:45Z-21:00Z (15 min) rc=0, raw/ decoded/ charts/ (3 PNG) + summary.md + SHA256SUMS written under OTGW-field-data/remote-telemetry/. A 15 min window ending 'now' (22:11Z) was refused cleanly, nothing written: the dashboard had no data for it (the unit has no boiler, data only from my SAT-simulation windows). 24 h window: rc=0, 5 non-null room points only. Fix made while smoking: the dashboard decodes a 24 h series server side in ~75 s, so dash_get timeout raised 60 s -> 300 s. Unit tests: 15 OK (python -I tests/test_dl_remote_telemetry.py, rerun after the fix). NOT done: tier B (frames, SAT ticks, events) needs a PocketBase token, none available; no push.

2026-12-04 23:5x otgw-poc-dev, follow-up commit lane/dl-rt-fix (from origin/dev af8c607fc). (1) dl_telemetry.py no longer holds a host: DEFAULT_DASH_URL/DEFAULT_PB_URL removed; URLs come from --dash-url/--pb-url or env OTGW_DASH_URL/OTGW_PB_URL; unset = exit 2 with a message naming the variable, nothing written (the PB URL only for tier B). Red first: tests.test_dl_remote_telemetry NoHostInTheRepo 3 FAIL on af8c607fc, 3 OK after; whole file 18 OK (python -I tests/test_dl_remote_telemetry.py).

(2) Cosmetics fixed and looked at in the real PNGs of a 24 h and a 6 h dashboard pull (synthetic-free real unit data, kept in a temp folder, deleted): legend of charts 1 and 3 no longer overlaps the footer (footer moved into the title row, legend 3 columns), chart 2 title shortened, lane label says SAT mode flag. (3) Field meaning found wrong: the dashboard series req is the SATTICK out= field and the firmware prints outsideTemp there (SATcontrol.ino:9087-9088), so chart 3 now labels it outside temperature; the dashboard UI label Requested (frontend/assets/device.js:70) is wrong for this data. mode is the tick pwm= flag = PWM ON phase commanded (SATcontrol.ino:8952-8958, :9091), not the control mode (mode= in the tick, SATtypes.h:54, not carried by tier A). SKILL.md: env URL setup, field meanings with file:line, required SAT + self-tune sections in every delivery (Robert 23:51). NOT verified: tier B path against a real PocketBase; the self-tune data path (SATTUNEH is debug text, not confirmed to reach the batches).

2026-12-05 00:5x tier B' (--source batches) built against a LOCAL FAKE of the dashboard route: the real route is in the dashboard repo lane/dash-batches (head 5e83be2, not merged, not deployed). tests/test_dl_remote_telemetry.py now 26 tests OK; the 8 new route/section tests are red on the old script (8 errors) and six mutants (no 429 retry, blocked not refused, ipv4 pattern dropped, no 8-day clamp, repeated hour counted twice, token sent to the route) each turn their own test red. Not verified: any pull against a deployed dashboard with real batches; --image decode of real debug text (tested only with synthetic strings for the tune and scan parts, the esp_image path is untouched code from decode_all.py); scan counts on real data.

2026-12-06 21:3x otgw-poc-dev: skill dl-remote-telemetry made ready for a 72 h window (coordinator order 21:15). Measured pull of one real unit, 72 h asked: 100 pages x 500, 49,635 records, 65.2 MB, 437 s at 4 s pause, all 200, data span only 53.7 h (first record 18 h after window start, cause not known). Changes: 500 per page, --pause (default 4), --strict (stop on first non-200), commit-charge wait above 98 % on Windows, decode_report first_t0/last_t0/span_hours/asked_hours, seq_breaks replaces the naive seq_gaps_missing_records (seq is composite, max-min is meaningless). Tests: tests/test_dl_remote_telemetry.py RED on old code for the 2 new tests (KeyError/AssertionError first_t0 missing), GREEN 28 of 28 after. NOT verified: a real pull with the new code (the 72 h run used my scratch wrapper with the same page/pause rules).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: tests/test_dl_remote_telemetry.py 28 of 28 OK (python -I); new tests red on old code (2 failures), green on fix; refuses invalid ids, writes only under OTGW-field-data. AC2: live smoke 15 min window on a bench unit (raw, decoded, 3 PNG, summary, SHA256SUMS); then real 24 h and 72 h pulls through the dashboard batches route (72 h: 49,635 records, 65.2 MB, 437 s, 4 s page pause). Pushed as 64808e5a3 on origin/dev. NOT verified: the new strict/pause skill code against the live route (only host tests and the earlier wrapper pull); the self-tune data path (SATTUNEH is debug text, not confirmed to reach the batches); scan counts on real data beyond the pulls done.
<!-- SECTION:FINAL_SUMMARY:END -->
