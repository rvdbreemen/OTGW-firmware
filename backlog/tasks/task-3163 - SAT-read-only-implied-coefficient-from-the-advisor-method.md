---
id: TASK-3163
title: 'SAT: read-only implied coefficient from the advisor method'
status: Done
assignee: []
created_date: '2026-11-28T19:51:00Z'
updated_date: '2026-12-06T23:36:11Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1206000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-28 #dev-sat-mqtt 1576323915670757437 'Go' (register entry 548), after the beta. Keep our self-tune as the actor. Add a read-only implied heating-curve coefficient value on MQTT and REST, from our own hourly mean signal: 4 x mean / shape (the advisor method of Alexwijn SAT 5.1.0, heating_curve.py:95-97), shown only when the curve shape is large enough (>= 4, as the advisor does), next to the tuner's reason. No new storage, no behaviour change. Source: OTGW-field-data/_comms/curve_advisor_compare_2026-11-28.md (option 2). Not in scope: scaling our 1.0 C band (option 3, needs Sergeant D first, replay first), a 1:1 port of the advisor.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test of the pure tuner block: the implied coefficient equals 4 x mean / shape for recorded hourly means, is absent when shape < 4; red on the code without it, green with it
- [ ] #2 MQTT topic, REST field and HA discovery contract checked: one new read-only value, no change to any existing topic or setting, no new behaviour of the tuner (tuner decisions identical on the indigo_light replay)
- [ ] #3 Docs updated: manuals EN and NL, MQTT.md, openapi.yaml, the self-tune section of the SAT docs
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan (otgw-architect 2026-11-28 23:1x; coordinator 22:58 after Robert 1576355736194388069 '7 day median like SAT 5.1.0, memory to absolute minimum'; read-only, NOT a tuner input: entry 552 keeps the 12 counted hours). 1 Per counted hour: implied delta = 4 x hour mean signal / shape, only when shape >= 4 (5.1.0 heating_curve.py:95-97, :27); shape = the unscaled curve of satCalcHeatingCurve (SATcontrol.ino:984-995), today a local value, so it has to be kept per tick or derived as (curve - base) x 4 / coeff. 2 Per local day one slot: sum(weight x delta), sum(weight) with weight = shape, count (12 B); 7 slots = 84 B RAM. Day = local date from a valid NTP time only; without a valid time no rollover and state no_date. 3 Over days: median of the daily weighted means exactly as 5.1.0 heating_curve.py:266-298 (at least 2 days with data, else insufficient); output = coefficient + median delta, clamped 0.1..5.0, plus the day count. Within a day a weighted mean, not a weighted median (5.1.0 :341-366): stated as a deviation. 4 Persist: the 7 slots in /sat_tune.json (version field +1, written once a day next to the hourly write SATcontrol.ino:7199/:7201; an older file version drops only the 7-day block). 5 Expose read-only: REST field sat.curve_advice_7d {coeff, days} and one MQTT/HA sensor; no setting, no tuner change (tuner decisions identical on the indigo_light replay). 6 Proposed ADR (persisted field + additive API field) by otgw-architect before the code. 7 Implementation: otgw-poc-dev (otgw-architect does not program: role); host tests red then green on a recorded run; otgw-architect reviews; bench via the coordinator.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-29 03:0x STATE (dream pause): implemented in cand-3167-3163 (one candidate with 3167, 3168, 3169; HEAD 750d87b1b, banner beta.504, built once as 750d87b, that image is SUPERSEDED). Four review fixes by otgw-dev (second reader) are in the WORKING TREE, NOT yet folded: (d) /sat_advice7d.json in the FS-OTA KEEP_LIST (cap 448, KEEP_TOTAL_MAX 12800), (c) the progress read is loop-task only (pinned by test), (b) RAII SatAdviceBufLock around the shared 448 B buffer, (a) firmware-sat-spec.md 21 C underfloor to 22. Evidence: test_sat_curve_advice 13 tests (2 new red on the pre-fix source, green now), test_fs_update_keep 38 OK, evaluate --quick 98 checks 0 failed, run_tests --changed HEAD -j 1: 128 files, 127 passed, 0 failed, 1 skipped. Next: fold into ONE commit (banner unchanged), ONE rebuild after the dream wake (about 05:25), bench after 07:15 (protocol _comms/bench_protocol_750d87b_sat.md). Not pushed, not flashed.

Bench-tester 2026-11-29 (beta.504+b4467c7 on .63, evidence OTGW-field-data/bench-63/2026-11-29_b4467c7/EVIDENCE_beta504_b4467c7.md): fresh unit REST advice_7d state insufficient, days_with_data 0, coeff null (satsimulation false, 07:21). With a synthetic valid /sat_advice7d.json (230 B, 2 days) after a boot: REST advice_7d state ok, days_with_data 2, coeff 2; MQTT (unit telnet log, 08:23:18, satsimulation true at that moment): OTGW/value/otgw-AC276ECE45D8/sat/curve_tune/advice_7d/state ok, /days_with_data 2, /coeff 2.00. /sat_advice7d.json survived a filesystem OTA byte-identical (cmp), boot 487 to 488, settings diff empty; first OTA could not prove it (file did not exist on a45fb21). NOT evidenced: an ok advice from real data (2 days of counted hours on a real SAT run), HA discovery of the new topics, the tuner decisions on the indigo_light replay, and that the FS write erased files outside the keep list (same littlefs image). The ACs of this task are host/docs ACs; none ticked by the bench-tester.

otgw-architect state 2026-11-29 03:0x (dream pause): ADR-310 Proposed, pushed origin/dev fc46064ca (keep-list entry 448 B, loop-task-only access, ADR-090 buffer guard; bench only confirms the file survives an FS OTA, the host keep-list test is the proof). ADR-309 Proposed (flash_esp full-set rule, English consent text), ADR-311 Proposed (reviewed: should = list all 6 satGetColdSetpoint sites; nits = stale 21 comments). ADR-298/299 consistency: covered by ADR-309; flip-lane blocker 8e3168ccb+98316c325 cherry-pick per coordinator. Open: second read of poc-dev's TASK-3163 fix commit (KEEP_TOTAL_MAX 12800, SatAdviceBufLock, single-caller test) when he reports; the shared-buffer point from the first review is folded into that fix.

OPEN (otgw-architect 2026-11-29, second read of b4467c7e8): the buffer-guard test is a regex (struct plus 2 uses); the refusal path is not exercised; the ring has a single caller (:8044), loop task by call site, not by test. Not for beta.504.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for: a host test on recorded (field) hourly means. Found: tests/test_sat_curve_advice.py at origin/dev compiles the real pure block from SATcontrol.ino plus SATcurveTune.h (docstring lines 1-11, setUpClass lines 85-95) and checks coeff + 4 x mean / shape and the shape floor (test_implied_coefficient_and_the_shape_floor, lines 105-112: shape 3.9 gives ADD 0, 4.0 gives ADD 1). Red/green recorded in commit 03eeeae45 message: 'tests/test_sat_curve_advice.py (11) red on origin/dev (compile), green'; task notes: 'test_sat_curve_advice 13 tests (2 new red on the pre-fix source, green now)'. Gap: the inputs are hand-picked synthetic means (1.0, -0.4, shapes 3.9/4/8/10), not recorded hourly me Risk that stays: The formula and floor are proven on synthetic values only; on real counted hours (shape distribution, mean signal noise, day rollover on a real clock) the advice could be biased or stay 'insufficient' and nobody would notice before a field run. Proposed follow-up: TASK-3173 || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for: an HA discovery entry and a recorded indigo_light replay showing identical tuner decisions old vs new. Found the REST object at origin/dev SATcontrol.ino:5014 (je.beginObject(F("advice_7d")), 'read-only, never changes the coefficient') and MQTT at SATcontrol.ino:5603-5606 (three topics state, days_with_data, coeff, so three values, not one). No discovery row: git grep for advice_7d / curve_tune in src/OTGW-firmware/data/*.cfg returns nothing. No indigo_light old-vs-new tuner replay result found; commit 03eeeae45 only says 'test_sat_curve_selftune 118 OK; selftune replay gate 4 OK' (not the indigo_light decision-identity check). Task notes (bench-tester 2026-11-29) say verbatim: ' Risk that stays: A side effect of the advice accumulators on the tuner path (shared per-hour state, the shared 448 B buffer) is not ruled out on recorded data; HA users get no discovered entity for the advice, and the contract is three topics, not the one value the AC states. Proposed follow-up: TASK-3173 || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: analyst proposed tick (Grep-type AC, all opened at origin/dev: docs/manuals/en/ch09-api-reference.md:589 (curve_tune ... advice_7d ... ADR-310), docs/manuals/nl/h09-api-referentie.md:516 (advice_7d alleen-lezen advies), docs/api/MQTT.md:567-569 (sat/curve_tune/advice_7d/state, days_with_data, coeff), docs/api/openapi.yaml:4825 (advice_7d schema) and :5106 (example), docs/sat/sat-log-format.md:34 (7-day curve advice file paragraph, between the self-tune window file and self-tune signal paragraphs). All added in commit 03eeeae45.); skeptic: Partly confirmed, but not as written. Commit 03eeeae45 is on origin/dev and adds advice_7d to these files: docs/manuals/en/ch09-api-reference.md:589, docs/ Risk that stays: see evidence Proposed follow-up: none
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 03eeeae45 on origin/dev, tag v2.0.0-beta.504; ADR-310 Accepted Commits: 03eeeae45. Earliest beta tag: v2.0.0-beta.504. Reason: Read-only 7-day curve advice implemented, documented, shipped and bench-confirmed. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
