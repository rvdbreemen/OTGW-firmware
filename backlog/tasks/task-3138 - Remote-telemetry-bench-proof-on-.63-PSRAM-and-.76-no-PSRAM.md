---
id: TASK-3138
title: 'Remote telemetry: bench proof on .63 (PSRAM) and .76 (no PSRAM)'
status: To Do
assignee:
  - '@otgw-bench-tester'
created_date: '2026-11-27T19:10:00Z'
updated_date: '2026-12-11T01:59:46Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1188000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's order (relayed by the coordinator 2026-11-27 19:5x): remote telemetry in the next beta (target Sat 28 Nov 20:00), opt-in, off by default, PSRAM boards only, experimental. Governing: ADR-218 (outbound TLS, PSRAM only), ADR-263 (PSRAM buffers), ADR-268 (one recorder, diagRec retired), ADR-299 (opt-in ask), and the new remote telemetry data-contract ADR (Proposed, otgw-architect, tonight). Existing work on lane-poc-merge: TASK-2937, 2984, 3001, 3010, 3026, 3092. Owner: otgw-bench-tester.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 .63: off after the update; on via the dialog; uploads arrive at the collection point; a block pauses with back-off; switch-off stops at once; 60 min soak, heap flat, no restart
- [x] #2 .76: no dialog, row disabled, an on-write ignored, no TLS attempt (telnet and counters)
- [ ] #3 A recorded sample checked against the never-collected list
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-poc-dev (lane, not the owner), AC3 field side, tool only: AC3 stays unticked, the bench sample of the bench-tester stands. New spec TASK-3138-AC3 in the field-proof evaluator (TASK-3387 tool, .claude/skills/dl-remote-telemetry): it checks a real download against what it can show of the never-collected list (docs/telemetry/field-list.md section 3, ADR-302 decision 3). Rows 1, 2, 4, 5 (IPv4, MAC, .local-style host name, e-mail) by the AC5 patterns over events, SAT ticks, frames, series and, where scanned, the debug text. Rows 6 and 7 by a copy of the firmware rule diagRedactSetting (localRecording.h): a setting whose field name holds pass, key, token, secret, user, mac, url, psk or auth must carry only set or empty, every other setting a plain number, a boolean, set or empty; values are counted, never kept. Row 8 by the AC4 location count. Row 9 by the events telnet_key, bridge_in and date, which the firmware never writes. One finding in any row is a FAIL; PASS needs 2 units, 1000 events, 50 setting values and debug text scanned for at least one unit (minimums are pilot proposals), and names what it does not check: SSID and AP password values, host names with an ending the scrub does not know and a user name inside a debug line (ADR-312), the PocketBase record. Evidence: tests red first (generator 1 error, evaluator 4 errors), then tests/test_field_facts.py 11 OK and tests/test_field_proof.py 28 OK; 14 of 14 mutants caught (6 in the generator, 8 in the evaluator; one escaped at first and a regenerate check was added); test_buildledger 26 OK, test_dl_remote_telemetry 31 OK, evaluate.py --quick 104 passed 0 failed. Real downloads, dry run, nothing written to a ledger: 6 field units (bench unit left out), 13 build entries, 1794609 events scanned, 0 pattern hits of any of the six patterns in events, SAT ticks, frames and series; 5904 setting events of which 4279 plain, 978 set or empty, 647 secret-named all set or empty, 0 free text, 0 secret leaks, 0 unreadable; 0 events of telnet_key, bridge_in or date; 0 location values finer than 0.1 degree. Verdict per build: INSUFFICIENT for all 8 builds, because the debug text was not scanned (scans on hold) and for 5 of them only one unit sent data. So there is no finding in any checkable row, and no PASS yet. NOT verified: the debug text of every unit except the earlier 574 scan, the SSID values, the PocketBase record, and anything on the bench unit.
<!-- SECTION:NOTES:END -->
