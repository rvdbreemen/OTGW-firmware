---
id: TASK-3483
title: >-
  SAT: remove the shipped 7-day curve advice (ADR-310 advice, REST object, MQTT
  topics, /sat_advice7d.json) from 2.0.0
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-16T20:23:51Z'
updated_date: '2026-12-19T14:57:26Z'
labels:
  - sat
  - removal
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1393000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 2026-12-16 around 21:1x (register entry 675, option chosen: 'Ook verwijderen'): the 7-day curve advice that shipped under ADR-310 (TASK-3163, beta.504) is removed from 2.0.0, after TASK-3173 was dropped (entry 674). This task removes it. Low priority: after TASK-3217 and the SAT lane; no code and no lane yet. The file:line list is in the notes. A Proposed ADR that withdraws the advice parts of ADR-310 (decision 9 included) and ADR-331 is drafted by the architect; it must be Accepted by Robert before the removal commit lands.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every surface in the notes list is removed (advice code, REST object advice_7d, MQTT topics sat/curve_tune/advice_7d/*, /sat_advice7d.json handling, keep-list entry, docs, openapi); a grep for satAdvice, SatAdvice, advice_7d, sat_advice7d and advice_reset over src, docs (except release notes, ADRs and the register), tests and scripts finds nothing but history.
- [ ] #2 The self-tune is unaffected: existing tuner and PID tests pass unchanged and one test shows the tuner decision and file are unchanged. The advice state lives inside the tuner structures (SATcurveTune.h:182 advState, :210-218 SatAdvice types; TASK-3237 AC2 asserted the advice slot bytes): the task decides and states whether those bytes are removed with a file version bump and a migration test, or left in place and zero; the reason is in the task notes.
- [ ] #3 The web UI strings sat_curve_rec_* and curve_recommendation (v2.js:8326-8331, SATcontrol.ino:5208, TASK-1884) are a DIFFERENT feature (hourly curve recommendation) and stay; the notes name the grep that shows they are not fed by the 7-day advice. Robert decides separately if they should go too.
- [ ] #4 Home Assistant effect stated and checked: ADR-310 added no HA discovery row for advice_7d, and the topics are published without retain (SATcontrol.ino:5779-5782), so no discovery entity and no retained message needs cleaning; a user with a hand made MQTT sensor on these topics sees it go unavailable; this is named in the release note.
- [ ] #5 /sat_advice7d.json: the keep-list entry is removed (OTGW-ModUpdateServer-esp32.h:981-989, tests/test_fs_update_keep.py) and the task decides and states whether a leftover file on flash is deleted once at boot or left as a harmless 320 byte leftover; test for the choice.
- [ ] #6 docs/api/MQTT.md (lines 568-570), docs/api/openapi.yaml (4835, 5116), docs/manuals ch09 and h09, docs/MANUAL.md, docs/diagnostics/sat-event-list.md, docs/sat/sat-log-format.md and docs/sat/sat-msgid-inventory.md are updated; the release note of the shipping build has a BREAKING line naming the removed REST object and topics.
- [ ] #7 tests/test_sat_curve_advice.py is removed or inverted (a test that the topics and the REST object are absent: red on the old source, green on the new); tests/test_sat_curve_selftune.py, tests/test_fs_update_keep.py and tests/webui/sat-tune-needs-loc-order-3179.test.mjs are adapted; one file at a time for the web UI test.
- [ ] #8 Static DRAM and flash deltas measured from an old versus a new esp32-combo build and reported in bytes (the advice RAM ring was about 100 B plus code).
- [ ] #9 Bench on .63 by the bench-tester after an update from a build that has /sat_advice7d.json: the unit boots, no advice topic is published, no crash, the settings diff is empty, SAT self-tune progress still reports; ledger lines.
- [ ] #10 TASK-3177 (daily SATADV log line) is closed as void by reference to this task; TASK-3238 (REST and UI surface inventory) and TASK-3237 AC2 are checked and the result noted here.
- [ ] #11 python evaluate.py --quick shows no new FAIL; python scripts/run_tests.py is green; the firmware commit carries its own prerelease bump; the superseding ADR is Accepted by Robert before the commit lands.
- [ ] #12 Flash script keep lists: /sat_advice7d.json is removed from MIGRATE_KEEP_FILES in flash_otgw.bat (:272) and flash_otgw.sh (:510), and tests/test_fs_update_keep.py (:92 size entry, :99 TOTAL_MAX comment and value, :165 source map) is adapted; the new TOTAL_MAX is stated in the notes
- [ ] #13 docs/api/README.md (:1191, advice_7d in the curve_tune row) and .claude/skills/dl-remote-telemetry/SKILL.md (:180, :185) no longer name the advice; the AC1 grep also covers flash_otgw.bat, flash_otgw.sh and .claude/skills
- [ ] #14 The shape chain stays and a new test goes red when the shape feed is deleted: the test runs the real glue that sets ti.shape (SATcontrol.ino:9527) and shows the tuner step is the sized step, not the fixed minimum SAT_CT_STEP_MIN; the shape comments (TASK-3163 says the 7-day advice only) are rewritten to ADR-319 and ADR-320; satTuneLocalHourOfStart (SATcontrol.ino:8108-8120) and the h field of /sat_tune.json stay
- [ ] #15 KEEP_TOTAL_MAX (OTGW-ModUpdateServer-esp32.h:999) and TOTAL_MAX (tests/test_fs_update_keep.py:99, asserted equal at :155) are lowered together or neither; the AC1 grep list is the one of the ADR (adds SAT_CA_, advDays, advCoeff, _sat_adv, s_ct_adv, SAT_ADV_, SATADV, SAT_TUNE_ADVICE); TASK-3239 is read without the side-by-side with the advice and the notes say how
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Risk class A (SATcontrol.ino plus keep list, no SAT control behaviour change, entry 675 is Robert's decision, ADR-352 Accepted). Worktree wt-3483 off origin/dev ad3f4c78e, anchors re-read at HEAD. 1) Red first: tests/test_sat_curve_advice.py inverted to an absence test (topics sat/curve_tune/advice_7d/*, REST advice_7d, /sat_advice7d.json handling, keep-list entry): red on old source, green on new (AC7). 2) Remove advice code in SATcontrol.ino (REST object, MQTT publish and shadows, ring, file code, restore call at the satTuneRestoreWindow line, progress fields) and the SatAdvice types plus advState/advDays/advCoeff in SATcurveTune.h; decision AC2: no file version bump (satTuneFormat writes no advice field), RAM fields removed, test that tuner decision and file are unchanged. 3) Keep shape chain (satCurveShape, ti.shape, cShapeSum/cShapeTicks, curShape, winShape, h field, satTuneLocalHourOfStart); new test runs the real glue and goes red when the shape feed is deleted (AC14); rewrite shape comments to ADR-319/320. 4) Keep list: OTGW-ModUpdateServer-esp32.h entry and KEEP_TOTAL_MAX, tests/test_fs_update_keep.py TOTAL_MAX lowered together (AC5, AC15), flash_otgw.bat/.sh MIGRATE_KEEP_FILES (AC12); leftover file on flash: decide and test (default: left as harmless leftover unless a one-time delete is cheap). 5) Docs/skills (AC6, AC13): MQTT.md, openapi.yaml, ch09, h09 via otgw-docs, MANUAL.md, sat-event-list, sat-log-format, sat-msgid-inventory, docs/api/README.md, dl-remote-telemetry SKILL.md. Curve_recommendation UI strings stay (AC3, grep named in notes). 6) Proof: AC1 grep over the ADR-352 list; AC2/7/14/5/12/15 host tests; AC4 by code read; AC8 one new esp32-combo build vs the existing beta.671 artifact (bytes); AC9 host test now per hard rule, bench request for Monday; AC10 close 3177 as void, check 3238 and 3237 AC2; AC11 all tests/test_sat_*.py one at a time, evaluate --quick, run_tests, own bump. Release note BREAKING line to the coordinator.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
File:line list at origin/dev 1c848113e (read, nothing run). SATcontrol.ino: REST object advice_7d at :5188; MQTT publish at :5779-5782 (state, days_with_data, coeff; retain false); advice ring and file code at :7412-7516 (satAdviceClear :7432, satAdviceNoteHour :7514 declared), :7695, :7741, :7778-7885 (_sat_adv :7790ish, satAdviceToday :7802, restore with LittleFS.remove at :7860, satAdviceFillProgress :7879). SATcurveTune.h: advState :182, SatAdviceSlot :210, SatAdvice :211-216, SatAdviceState :216, SatAdviceOut :217-. OTGW-ModUpdateServer-esp32.h: keep list entry '/sat_advice7d.json' 448 B at :989 with comment :981.

Tests and docs: tests/test_sat_curve_advice.py (12 mentions), tests/test_sat_curve_selftune.py (4), tests/test_fs_update_keep.py (3), tests/webui/sat-tune-needs-loc-order-3179.test.mjs (1). Docs: docs/api/MQTT.md:568-570, docs/api/openapi.yaml:4835 and :5116, docs/manuals/en/ch09-api-reference.md, docs/manuals/nl/h09-api-referentie.md, docs/MANUAL.md, docs/diagnostics/sat-event-list.md, docs/sat/sat-log-format.md, docs/sat/sat-msgid-inventory.md. Release notes beta.504 and beta.522 are history and stay. ADR-310 (Accepted, decision 9 at :123 is the unbuilt 5.1.0 amendment) and ADR-331 (Accepted, advice_reset) are superseded in the advice parts by a Proposed ADR drafted by the architect.

Important finding, 2026-12-16 architect: the web UI strings sat_curve_rec_insufficient/increase/decrease/hold (v2.js:1786-1789) belong to curve_recommendation (TASK-1884, hourly mean room error against twice the PID deadband; v2.js:8326-8331 reads d.curve_recommendation, SATcontrol.ino:5208), NOT to the 7-day advice. The coordinator's scope list named them; this task keeps them unless Robert says otherwise (AC3). Open: whether the advice_reset command of ADR-331 (REST POST /api/v2/sat/advice_reset and MQTT sat/advice_reset) shows up in the grep list above; the architect did not locate its handler in this read and it must be found by the implementer (grep advicereset and advice_reset over src found no match at 1c848113e except what is listed, so it may never have shipped; to be checked against ADR-331's status).

2026-12-18 architect (anchors re-read at origin/dev 0e4777c24; the list above is at 1c848113e): five surfaces were not in the list above: flash_otgw.bat:272 and flash_otgw.sh:510 (MIGRATE_KEEP_FILES contains /sat_advice7d.json), docs/api/README.md:1191 (advice_7d in the curve_tune row), .claude/skills/dl-remote-telemetry/SKILL.md:180 and :185, tests/test_fs_update_keep.py:92, :99 (TOTAL_MAX raised by TASK-3163) and :165. Added as AC12 and AC13. CHANGELOG.md:268 and :276 and the release notes are history and stay.

Moved anchors at 0e4777c24: REST object SATcontrol.ino:5243, topics :5860-5863 (each call ends in false = no retain), ring and file code :7511-7600 and :8077-8182, SATcurveTune.h advState :224 and types :246-263, docs/api/MQTT.md:569-571, docs/api/openapi.yaml:4862 and :5182. The curve_recommendation UI strings moved to v2.js:1791-1794 and :8358-8362 (their text starts with the words Curve advice, which is the hourly recommendation and stays). ADR-352 (Proposed, second reader pending) is the decision text.

2026-12-18 architect, Opus second read of the removal ADR (Proposed, still open for Robert). Do not delete the shape chain: satCurveShape SATcontrol.ino:1002, ti.shape :9527, cShapeSum/cShapeTicks :7175, curShape :7224, winShape :7421 and the h field of /sat_tune.json feed the tuner step size (g = shapeSum/shapeN*0.25, :7356-7357); their TASK-3163 comments say advice only, which is wrong. The range :8077-8182 is not all advice: satTuneLocalHourOfStart :8108-8120 is the tuner clock (ADR-320 P3, called :7971) and stays.

AC2 premise corrected: advState, advDays and advCoeff (SATcurveTune.h:224-226) are SatTuneProgress RAM fields, satTuneFormat (SATcontrol.ino:7445-7458) writes no advice field, so there is no file version bump and no migration test; TASK-3237 AC2 only guards that a tuner step never writes an advice slot. The RAM saving is about 550 B of static RAM (ring about 90 B, _sat_advBuf 448 B, three publish shadows :5857-5859, three progress fields), measure it for AC8. The boot restore call satAdviceRestore is at SATcontrol.ino:8034 (on the satTuneRestoreWindow line); the pure block ends at :7606. tests/test_sat_curve_selftune.py :104-108 (stubs) and :1729-1735 (test_advice_slots_are_not_touched_by_a_step searches for SatAdvice, satAdvice, _sat_adv) must be adapted, AC7. .wolf/cerebrum.md:24 mentions advice_7d, a note for the next session only. Open for Robert: whether the sat_curve_rec_* strings stay (AC3, architect recommends stay).

2026-12-19 otgw-docs: when this task lands (status In Review or Done), TASK-3173 must be revisited: its 15 'Waiver AC<N> (Robert, interactive 15:39)' lines (choice 'Superseded door ADR-352 (Aanbevolen)', written as waivers because this removal had not landed) are then rewritten as 'Superseded AC<N>: TASK-3483 | <reason>' lines, one per AC.
<!-- SECTION:NOTES:END -->
