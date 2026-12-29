---
id: TASK-3138
title: 'Remote telemetry: bench proof on .63 (PSRAM) and .76 (no PSRAM)'
status: To Do
assignee:
  - '@otgw-bench-tester'
created_date: '2026-11-27T19:10:00Z'
updated_date: '2026-12-29T06:01:35Z'
field_updated_at:
  content: '2026-12-29T06:01:35.975Z'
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
- [x] #3 A recorded sample checked against the never-collected list
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-poc-dev (lane, not the owner), AC3 field side, tool only: AC3 stays unticked, the bench sample of the bench-tester stands. New spec TASK-3138-AC3 in the field-proof evaluator (TASK-3387 tool, .claude/skills/dl-remote-telemetry): it checks a real download against what it can show of the never-collected list (docs/telemetry/field-list.md section 3, ADR-302 decision 3). Rows 1, 2, 4, 5 (IPv4, MAC, .local-style host name, e-mail) by the AC5 patterns over events, SAT ticks, frames, series and, where scanned, the debug text. Rows 6 and 7 by a copy of the firmware rule diagRedactSetting (localRecording.h): a setting whose field name holds pass, key, token, secret, user, mac, url, psk or auth must carry only set or empty, every other setting a plain number, a boolean, set or empty; values are counted, never kept. Row 8 by the AC4 location count. Row 9 by the events telnet_key, bridge_in and date, which the firmware never writes. One finding in any row is a FAIL; PASS needs 2 units, 1000 events, 50 setting values and debug text scanned for at least one unit (minimums are pilot proposals), and names what it does not check: SSID and AP password values, host names with an ending the scrub does not know and a user name inside a debug line (ADR-312), the PocketBase record. Evidence: tests red first (generator 1 error, evaluator 4 errors), then tests/test_field_facts.py 11 OK and tests/test_field_proof.py 28 OK; 14 of 14 mutants caught (6 in the generator, 8 in the evaluator; one escaped at first and a regenerate check was added); test_buildledger 26 OK, test_dl_remote_telemetry 31 OK, evaluate.py --quick 104 passed 0 failed. Real downloads, dry run, nothing written to a ledger: 6 field units (bench unit left out), 13 build entries, 1794609 events scanned, 0 pattern hits of any of the six patterns in events, SAT ticks, frames and series; 5904 setting events of which 4279 plain, 978 set or empty, 647 secret-named all set or empty, 0 free text, 0 secret leaks, 0 unreadable; 0 events of telnet_key, bridge_in or date; 0 location values finer than 0.1 degree. Verdict per build: INSUFFICIENT for all 8 builds, because the debug text was not scanned (scans on hold) and for 5 of them only one unit sent data. So there is no finding in any checkable row, and no PASS yet. NOT verified: the debug text of every unit except the earlier 574 scan, the SSID values, the PocketBase record, and anything on the bench unit.

2026-12-11 otgw-poc-dev, AC3 tool tightened (coordinator order, own finding): a PASS must never be weaker than its first word. Before: the evaluator asked only that debug text was scanned for SOME unit (debug lines above 0), while the events rule asks for min_units (2) units; on real data that gave PASS for 574+46af8c8 (debug text of 1 of 4 units) and 581+a16d813 (1 of 2 units), each naming its coverage in the sentence. Now: INSUFFICIENT unless debug text was scanned for at least min_units units (new helper debug_short in field_proof.py, used by the AC3 evaluator and by the AC5 evaluator; the AC5 spec has min_units 1, so its outcome does not change). Evidence: tests/test_field_proof.py new test test_debug_text_for_fewer_than_min_units_units_is_insufficient_never_pass red first (AssertionError Lists differ ['PASS'] != ['INSUFFICIENT']), then green, 31 of 31 OK (28 before); guard test: 2 of 3 units with debug text stays PASS and names the coverage; third test: a spec without the debug need still refuses one unit by itself (needed because the new rule hid the units rule, mutant E8 had escaped). Mutants 17 of 17 caught (14 old, E4 rewritten on the helper, new E9 one unit is enough, E10 min_units + 1, E11 rule never short). Dry run on the scratch facts after the 3sbc debug scan: 574+46af8c8 and 581+a16d813 PASS became INSUFFICIENT (debug text scanned for 1 of 2 units needed); REVIEW row for 581+a16d813 (word hits, counts only) unchanged. FIELD-PROOF.md says 2 units for the debug text. Local commit on lane/poc-fieldproof, not pushed. Not verified: debug text of any unit other than 3sbc (vuon scan running); no ledger row written for AC3.

Waiver AC3 (Robert, interactive 13:56): "A: afvinken op bench + veld" for "A recorded sample checked against the never-collected list (waived: everything the scanned patterns do not cover)"

2026-12-11 otgw-docs, context of the waiver line above and of the tick, on the coordinator's order. Robert answered question 9 of 23 (TASK-3138 AC3) interactive 13:56 (the time the answer batch of questions 2 to 9 reached the coordinator; the harness gives no per-answer minute), by picking the option labelled 'A: afvinken op bench + veld' (label as relayed by the coordinator). AC3 is ticked on the two bench rows of the bench-tester on .63 (build ledger OTGW-field-data/_builds/2.0.0-beta.581+a16d813.md, lines 39 and 40: 260 records, debug text decoded from 256, ipv4 0, mac 0, ssid word 0, host name 0, mqtt user word 2, both the numeric preset field of a SAT log line, not a user name). The field rows are support only (TASK-3387: field rows tick no older AC): the same ledger lines 45 to 47 (2 of 2 units with debug text, ip 0, mac 0, host name 0, e-mail 0 in 316365 lines) and OTGW-field-data/_builds/2.0.0-beta.574+46af8c8.md lines 44 to 46 (debug text for 2 of 4 units, ip 0, mac 0, host name 0, e-mail 0 in 5730969 lines); the word hits were read by a human (otgw-poc-dev) and carried no free-text value. The Final Summary names only the scanned patterns (ipv4, mac, ssid word, .local .lan .home .internal host names, e-mail, user and password words) and says: met in one half, waived in the other (TASK-3401). WAIVED half, not covered by those patterns: the blacklist gaps listed in ADR-312, e-mail in the debug text of .63 (the bench scan did not include it), SSID and AP password values on field units, the debug text of 2 of the 4 units on build 574, and the PocketBase record (TASK-3010 AC5). Risk that stays: a value without a recognisable word, a host name with an unknown ending, an MQTT name of 1 or 2 characters. Follow-up: none new; TASK-3280 and TASK-3010 AC5 stay as they are. AC1 of this task stays open.

2026-12-29 07:00 otgw-docs: AC1 stays open. Done: the dialog, consent, upload and switch-off parts (bench-63/3138_20261229/). Still running: the 60-min soak 3138-soak-u63 on .63 from 06:51:58, ends ~07:57 (ledger 2.0.0+4391a16 row 51; analysis and heap/no-restart row after it). Open: 'a block pauses with back-off' awaits Robert's yes for the dashboard-builder pause of the .63 collection point.
<!-- SECTION:NOTES:END -->
