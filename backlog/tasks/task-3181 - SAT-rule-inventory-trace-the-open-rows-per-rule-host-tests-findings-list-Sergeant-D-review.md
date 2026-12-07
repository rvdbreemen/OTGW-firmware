---
id: TASK-3181
title: >-
  SAT rule inventory: trace the open rows, per-rule host tests, findings list,
  Sergeant D review
status: To Do
assignee:
  - '@otgw-docs'
created_date: '2026-12-02T05:59:00Z'
updated_date: '2026-12-07T05:01:19Z'
labels:
  - sat
milestone: 2.1.0
dependencies: []
ordinal: 1212000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Remainder of TASK-3037 (closed for the inventory by Robert, CLI, 2026-12-02, relayed by the coordinator). The inventory docs/sat/sat-msgid-inventory.md exists; 14 rows are still marked 'not traced'. Branch rule from the notes of TASK-3037 (Robert, #dev-sat-mqtt, 2026-11-22: 'this is a separate branch for now'): code for the ID25 and flame principle goes on one branch off origin/dev; merging it into dev needs Robert's explicit yes. Docs and the inventory stay on dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every row of docs/sat/sat-msgid-inventory.md is traced with file:line on the then current origin/dev (none marked 'not traced')
- [x] #2 The inventory is a reference document of how SAT works per rule: inputs, outputs, source entry and file:line, checked against docs/sat/sergeant-d-corrections.md
- [ ] #3 Per rule a host test that calls the real code and goes red when the rule is broken
- [x] #4 Findings listed: rules without a register entry and entries without a rule
- [ ] #5 Sergeant D reviews the document and his answers are recorded as register entries
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 23:4x otgw-docs, triage. Verdict KEEP, 2.1.0, 0 of 5 ACs ticked. Fact: docs/sat/sat-msgid-inventory.md on origin/dev 5ebc5caa2 still has 14 rows containing 'not traced' (grep -c -i, counts lines). Order of work when it starts: AC1 and AC2 and AC4 are docs work in my lane (trace with file:line, check against the register by entry number); AC3 needs one host test per rule (otgw-dev); AC5 needs Sergeant D to review the document, and that goes through BlueFlame only (one voice, one question per message, plain words, release scope named), with each answer recorded as a register entry before any change. The ID25 and flame code stays on its own branch and merging it into dev needs Robert's explicit yes (hard stop, per the task text). Nothing started.

2026-12-07 04:5x otgw-docs: AC1 second pass done in docs/sat/sat-msgid-inventory.md (new section 'Traced rows', origin/dev 39d0ee46b): the 13 rows that said 'not traced' were traced by one reader each with file:line, then a second reader opened every cited line and tried to refute it. Second reader result: 7 confirmed with additions, 6 corrected (PWM schedule, boiler fault skip, outside temperature, curve self-tune, thermal learning, zone PIDs); the table is the merged result and the bullets under it list each correction. The old table rows now point to the new section instead of stale lines.

AC1 stays open on purpose: a few sub-points are still written 'not traced' in the new section where neither reader reached them (for example satApplyContinuous, satChEnableDecide and satCycleCheckPwmExits inside the PWM schedule row, stale-ID17 reset elsewhere, what SATcontrol.ino:6353 holds now). Source column lists only entry numbers named in code comments; the check against the register is AC2 and AC4 and not done. Test run: tests/test_docs_no_em_dash.py OK (2 tests), no em or en dash in the file. Not pushed: waiting for a coordinator docs slot.

2026-12-07 05:1x otgw-docs: AC2 and AC4 done in docs/sat/sat-msgid-inventory.md, new section 'Register check' (register HEAD c4bab33, code origin/dev c80a19889). AC2: all 32 rules (30 table rows plus SH= and SW=) checked against the register by one reader each: entries relied on, latest word and supersession, entries the row does not name, agree or conflict with the code. AC4: 166 register entries that no code comment, ADR, test or SAT doc names were classified (126 not a rule, 40 rule; 36 traced to file:line, 4 without code: entries 561, 595, 596 (minimum start value, TASK-3269, 2.0.0 per entry 600) and 570 (daily advice log line), each confirmed by a second reader; the gap claimed for entry 202 was refuted by the second reader). Also listed: 11 rules without a full register entry, 13 conflicts between the register's latest word and the code, stale or incomplete inventory rows.

Caveat kept in the document: the rule-pass findings (A, C, D) are one reader each, not second-read; only the entry-pass gaps had a second reader. The register is cited by entry number only. AC1 (sub-points still 'not traced'), AC3 (per-rule host tests) and AC5 (Sergeant D review through BlueFlame) stay open, so the task stays In Progress. The _pwm_mmRelease line now says confirmed by a second reader (otgw-dev), dead code, TASK-3148.

Register-vs-code points for a second reader (all ONE READER, not second-read, not published anywhere; a behaviour change goes only through Sergeant D via BlueFlame with a Q-id and release scope; section 'Findings, C' of docs/sat/sat-msgid-inventory.md has the file:line): 1. Entry 472: an invalid or older-than-60-s flow should hand control back; code only idles PWM (SATcontrol.ino:3065-3070, 3115-3119); TASK-3036 is the open task. 2. Entry 592: underfloor cold-cut hysteresis should be none (resume above 22.0, release open); code applies one 0.5 for all systems (SATcontrol.ino:143, 8754; SATchEnable.h:71-74); pending divergence. 3. Entry 532: a fresh 0.0 return should count as missing after the usual 5 minute wait; code treats it as missing at once (SATcontrol.ino:3144-3155). 4. Entry 348 with 518, 577: the continuous start sequence is said to be replaced; code still runs it (SATcontrol.ino:2551-2570). 5. Entries 197, 479 versus 376: heat pump minimum burn 600 s; band stop and cold cut wait a fixed 180 s (SATcontrol.ino:1425-1443, 1248). 6. Entry 510: an already raised heating-failure flag is kept in a band pause; code clears it before the bandOff check (SATcontrol.ino:8299-8305, 8310). 7. Entries 221 and 232: no CS resend in a fault; code keeps the 31 s keepalive in a fault on PIC boards (SATcontrol.ino:722-725, 731-746).

2026-12-07 05:4x otgw-docs: the 7 register-vs-code points are CONFIRMED by two readers and a judge (code origin/dev 7b6dac528, coordinator relay). Status per point, now in docs/sat/sat-msgid-inventory.md section Findings C: 1 entry 472 = TASK-3036 (not coded); 2 entry 592 = ADR-322 (Proposed) and TASK-3253 pending; 3 entries 532 and 545 = question to Sergeant D queued, code is the bug, change waits for his answer; 4 entry 348 = ruling needed, question queued; 5 heat-pump band 180 versus 600 s (entries 197, 376, 479) = question queued, register ambiguous; 6 entry 510 = code bug, TASK-3298 (otgw-dev); 7 CS keepalive in a fault (entries 221, 232) = question queued, PIC documentation OTGW-Commands.md:493. No firmware changed; nothing posted to Sergeant D by me.

2026-12-07 otgw-docs, AC1 third pass on origin/dev e9acbee35: 34 sub-points traced and read by a second reader who opened the cited lines (new section Residual trace in docs/sat/sat-msgid-inventory.md). Not closed: line 150 'and the register' is not a code item (dropped); line 158 'simulation overrides' second reader unclear (zone block runs only with iZoneCount > 1, SATcontrol.ino:6642; his text replaces the first); line 207 part (e) refuted (wrong labels at SATcontrol.ino:8605-8607 thermal-safe, 8635-8637 summer simmer, 8651-8653 valves closed, DHW path 8527 satSendMMDuringDhw; missed writers; his list replaces it). Nothing was run, code reading only.

2026-12-07 otgw-docs, AC3 rule to test map (new section Rule to test map in the inventory): 32 rules, covered 3, partial 26, none 3. 125 test files reached; per test kind: real-code 76, mixed 57, static-grep 35, re-implementation 2; red-if-broken by reading: yes 79, probably 58, no 29, unknown 4. Nothing was run and no mutant applied, so 'red' is a reading, not proof. AC3 stays open: it needs a test per rule that calls the real code and goes red on a mutant. That work goes to otgw-dev as tasks; the coordinator decides the task list.

2026-12-07 otgw-docs, AC1 round 2 (simulation overrides, iZoneCount <= 1 and > 1): traced and confirmed by a new second reader who opened the cited lines (section Simulation overrides in docs/sat/sat-msgid-inventory.md, origin/dev 4d0d989a6). The first table no longer contains the words 'not traced' (grep count 0 before the Residual trace section). Finding, no behaviour decision: SATtypes.h:629 defines iZoneCount as extra rooms (0-4) but the simulation gate SATcontrol.ino:6642 reads iZoneCount > 1, so one extra room gets no simulated zone; settingStuff.ino:788-794 defaults to 1 for a settings file without SATzonecount; the OFF-zone branch :6647 cannot trigger (nothing sets bOff). Nothing was run, code reading only.

2026-12-07 otgw-docs: AC3 stays open until TASK-3301, TASK-3302 and TASK-3303 are done (they add the slice harness and the missing real-code tests with a red-on-mutant AC each). The rule to test map in the inventory is the starting point; Batch C gaps (cycle stats, pressure band alarms, power clamp, DHW range, SH= restore, zone Kp and timeout, base offset, outside clamp, solar ECO, boiler status) wait until those three are done, by coordinator decision.
<!-- SECTION:NOTES:END -->
