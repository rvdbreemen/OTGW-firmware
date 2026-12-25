---
id: TASK-3422
title: >-
  SAT band stop waits 600 s of burn for a heat pump (ADR-343, register entry
  650)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-11T20:35:05Z'
updated_date: '2026-12-25T16:40:29Z'
field_updated_at:
  content: '2026-12-25T16:40:29.749Z'
  status: '2026-12-25T16:40:29.749Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
references:
  - >-
    docs/adr/ADR-343-sat-tolerance-band-a-heat-pump-s-ch-burn-runs-600-s-before-a-band-stop-amends-adr-250-and-adr-253.md
  - src/OTGW-firmware/SATcontrol.ino
priority: medium
ordinal: 1356000
workflow_history:
  - at: '2026-12-24T01:27:47Z'
    checked: {ac: [3, 5]}
  - at: '2026-12-25T16:38:39Z'
    checked: {ac: [4]}
  - at: '2026-12-25T16:40:29Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tolerance band stop takes effect only after the running CH burn has lasted 180 s today, for every heat source. Sergeant D decided that for a heat pump the burn runs 600 s first, the same figure as the PWM ON phase hold, and that gas boiler, hybrid and the AUTO source keep 180 s (register entries 650, 188, 197). ADR-343 (Proposed) records the decision. Code: satBandWaitsForMinBurn() in SATcontrol.ino (:1447) compares with PWM_HEATER_STARTUP_MS (:1257) in its continuous branch and calls satPwmColdCutWaitsForMinBurn() (:1436) in its PWM branch; satGetMinOnTimeSec() (:511) already returns 600 s for a heat pump and 180 s otherwise. Release: Robert's release call is open; register entry 650 records only Sergeant D's 2.0.0 view. Everything else stays as ADR-250 and ADR-253 have it: the 600 s minimum CH-off after a band stop, the flame-on anchors, the ignition wait and every other stop path.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 satBandWaitsForMinBurn() (SATcontrol.ino:1447) holds a band stop for max(satGetMinOnTimeSec(), 180 s) of CH burn in both branches, PWM and continuous: heat pump 600 s, gas boiler, hybrid and AUTO 180 s (ADR-343, register entries 650, 188, 197); a host test on the real function and the real band block, red on the old code and green on the fix, shows in PWM and in continuous mode: a heat pump keeps CH=1 at 179 s and at 599 s after its anchor and sends CH=0 at 600 s; a gas boiler, a hybrid and SAT_SRC_AUTO send CH=0 at 180 s, as today; for a heat pump the 600 s minimum CH-off of ADR-253 starts at the CH-off after the 600 s burn, not at the stop decision; the existing check that only the band calls the two helpers (tests/test_sat_cold_cut_min_burn.py:267-273) still passes; and a mutant that drops the heat pump figure turns it red
- [x] #2 The stale comments are fixed: SATcontrol.ino:1537 ("180 s for every source (pwm.py:53)") and the comment above satBandWaitsForMinBurn() (:1444-1446, "lasted 180 s") say 180 s for gas boiler, hybrid and AUTO and 600 s for a heat pump; comment text only
- [x] #3 python evaluate.py --quick shows no new FAIL; the commit carries its own prerelease bump (bin/bump-prerelease.sh); an esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [x] #4 Bench run by otgw-bench-tester on that esp32-combo build: it flashes, checks the unit reports the githash, chooses and runs the tests, records the result as a line in the build ledger and ticks this AC itself
- [x] #5 ADR-343 is accepted by the coordinator through adr accept after Robert's release call and the AC1 host test; the guideline-level sentence in its Status line goes away only through that accept
- [x] #6 The minimum-burn wait of the band (180 s, 600 s for a heat pump, ADR-343) is checked at the stop edge only: a lit flame younger than the minimum burn never ends a running band pause (register entry 659, Robert, Q-BAND5 option A; ADR-343 Proposed): a host test on the real band block, without hot water and with the room at target + 0.1 or above, red on the old code (the pause ends) and green on the fix; the 600 s minimum CH-off of entries 402 and 403 and the counts-as-passed case after a stop that began with CH off stay as they are
- [x] #7 The narration at SATcontrol.ino:8876 ('Heating pause waits for the 180 s minimum burn'), which reaches telnet and the web UI live log, names the minimum burn that applies: 180 s for a gas boiler, hybrid and AUTO, 600 s for a heat pump (ADR-343; ADR-250 Verification: the narration names the value the band decided on). A host test on the real band block reads the line for both sources.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
One figure for the minimum burn: new satMinBurnMs() = max(satGetMinOnTimeSec() s, PWM_HEATER_STARTUP_MS), used by the PWM ON phase hold and by both branches of the band wait (600 s heat pump, 180 s gas boiler, hybrid and AUTO). Stop edge only (entry 659): satBandWaitsForMinBurn() returns false while _sat_tolBandOff is set. Narration at the stop edge names the figure. Stale comments fixed. Verification: host tests on the real band block and the real satGetEffectiveHeatingSource and satGetMinOnTimeSec, red on a89ccd838 (OTGW_SAT_INO), green on the fix, mutants, neighbour files, evaluate quick; own bump beta.611 stacked on the TASK-3340 tip; build and bench only with the coordinator slot.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order, 2026-12-11. Citations were opened at origin/dev df657ed44. ADR-343 acceptance waits for Robert's release call and the AC1 host test; the coordinator accepts it through adr accept. The existing source check that only the band calls the two helpers (tests/test_sat_cold_cut_min_burn.py) must keep passing.

Release decided: Robert chose 2.0.0 for this change on 2026-12-11 (interactive, 22:18, the coordinator's stamp), recorded as register entry 654; it is his release decision only, the behaviour stays Sergeant D's entry 650. ADR-343 OQ1 (release) is answered by entry 654; OQ2 (acceptance after the AC1 host test passes old versus fix) stays open and is the coordinator's, AC5. Entry 654 also records that a hybrid keeps 180 s (entries 188 and 197), as ADR-343 says. Not built, no AC ticked; code facts at origin/dev 61a046583: satGetMinOnTimeSec() SATcontrol.ino:511-514, satBandWaitsForMinBurn() :1447-1452, PWM_HEATER_STARTUP_MS :1257.

2026-12-11 otgw-docs. Register entry 659 (Robert, interactive 2026-12-11, 23:2x by the coordinator's stamp, relayed): Q-BAND5 option A, the 180 s minimum-burn wait of the tolerance band applies at the stop edge only and never ends a running band pause. AC6 is added for it on the coordinator's word; release working assumption 2.0.0, Robert named none. Code as opened at origin/dev 39c47a1ec: satBandWaitsForMinBurn() SATcontrol.ino:1447-1452 (the same function as AC1), bandOff = !_sat_tolDemand && !satBandWaitsForMinBurn() at :8848, minHold :8854-8855, the stop-edge anchor :8860 (the 600 s count as passed when CH was already off), the resume narration :8872-8874. Today a running pause whose 600 s are over, or counted as passed, ends on the first tick with a lit flame younger than 180 s. Not built. ADR-343 was not opened by otgw-docs; whether it needs a sentence is the architect's call. No AC ticked, no other AC changed.

2026-12-12 otgw-docs, on the coordinator's order: AC6 reworded to the coordinator's wording (a lit flame younger than the minimum burn, 180 s and 600 s for a heat pump, never ends a running band pause). Source split: entry 659 (Robert, Q-BAND5 option A) names the 180 s wait of the post; the 600 s for a heat pump comes from entry 650 and ADR-343 (Proposed, AC1 and AC5 of this task), so that half of the wording stands or falls with AC1 and AC5. The code cites of the previous paragraph stay valid (SATcontrol.ino satBandWaitsForMinBurn :1447-1452, band block :8841-8877 at origin/dev 39c47a1ec); not re-opened for this rewording. AC6 stays unticked.

2026-12-12 otgw-docs, on otgw-architect's proposal relayed as the coordinator's order: AC1 now lists every check of the Verification section of ADR-343 (heat pump CH=1 at 179 s and 599 s and CH=0 at 600 s in PWM and continuous, gas boiler, hybrid and AUTO CH=0 at 180 s, the 600 s minimum CH-off of ADR-253 starting at the CH-off after the burn, the source check at tests/test_sat_cold_cut_min_burn.py:267-273, the mutant) and AC7 is new: the narration at SATcontrol.ino:8876 names the minimum burn that applies. Checked in this session at origin/dev e1a0f3984: the ADR-343 Verification bullets, the narration line at SATcontrol.ino:8876 (still the fixed text 180 s), the test lines 267-273 and ADR-250 :132. AC2 keeps 'comment text only', AC3 to AC6 are unchanged, nothing is ticked. The running-pause bullet of the ADR-343 Verification is covered by AC6.

2026-12-12 otgw-dev, IMPLEMENTED (lane/task-3422 in wt-3422, stacked on the TASK-3340 tip ebe369dac, local commit only, NOT built, NOT benched). src/OTGW-firmware/SATcontrol.ino: new satMinBurnMs() (ADR-343, entries 197, 479, 650) is the one figure; satPwmColdCutWaitsForMinBurn() and the continuous branch of satBandWaitsForMinBurn() compare with it; the PWM ON phase hold uses it too (minBurnMs); satBandWaitsForMinBurn() starts with if (_sat_tolBandOff) return false; so the wait guards the stop edge only and a young flame never ends a running pause (entry 659, Q-BAND5 A); the narration at the stop edge is now satNarratef_P with the real figure (180 or 600 s). Comments fixed: the block above the two helpers, the mapper comment (180 s for a gas boiler and a hybrid, 600 s for a heat pump), the two band comments. The band caller line stays byte-identical.

2026-12-12 otgw-dev, EVIDENCE old vs fix. tests/test_sat_cold_cut_min_burn.py extended (the real full tick, the real band block, the real satGetEffectiveHeatingSource and satGetMinOnTimeSec cut from the source; 1 s ticks for the exact boundary): GREEN on the fix: Ran 25 tests, OK (148 s and 74 s in two runs). RED on the old source a89ccd838 (SATcontrol.ino from that commit through OTGW_SAT_INO): Ran 25 tests, FAILED failures=13: 8 behaviour cases (heat pump stop at 600 s in PWM and in continuous, heat pump 600 s minimum CH-off, running pause with a young flame for gas, for a heat pump, in PWM on an ON-phase flame, and after a stop that began with CH already off, plus the narration case) , 4 mutant cases and 1 source pin whose edit targets do not exist on the old code; the 12 unchanged-behaviour tests (stop at 180 s, cutoff, dark flame) stay ok on both. Mutants, all RED on the fix: heat pump figure dropped in PWM (CH off at tick 220 instead of 640), in continuous (age 180 instead of 600), stop-edge guard dropped (pause ends at 840 in continuous, at 960 in PWM), AUTO mapped to the heat pump, the two existing ones (band-no-wait, cutoff-waits).

2026-12-12 otgw-dev, WHAT THE TESTS SHOW, per ADR-343 Verification. Heat pump: CH=1 on every tick up to an age of 599 s (so at 179 s and 180 s) and CH=0 at 600 s, in PWM (tick 640 from a flame edge at 40 s) and in continuous mode; gas boiler, hybrid and AUTO (the real mapper) send CH=0 at 180 s in both modes; the heat pump 600 s minimum CH-off counts from the CH-off after the burn (CH stays 0 for 599 s more, CH=1 again at 600 s). Running pause, entry 659: room at target + 0.1 or above, no hot water, nobody asking for heat: a flame younger than the minimum burn (gas 180 s, heat pump 600 s) does not end the pause in continuous mode, in PWM on a later ON phase, and when the pause began with CH already off; no Heating resumes line is logged. AC7: the line Heating pause waits for the 180 s minimum burn (gas, hybrid, AUTO) and the 600 s variant (heat pump) are read from the real band block. Honest limits: for a heat pump in PWM the ON phase ends on the same tick as the band stop (its hold is the same figure), so the test pins the stop tick (anchor + 600 s) and CH=1 before it, not on=1 at the stop; and on the old code the narration case fails because the old satNarrate_P is a no-op in the harness (not a behaviour difference).

2026-12-12 otgw-dev, NEIGHBOURS and gates. python scripts/run_tests.py -j 1 on test_sat_cold_hysteresis_source (4), test_sat_diag_events (18), test_sat_hp_pwm (35), test_sat_loop_branches (18), test_sat_max_tset (38), test_sat_overshoot_sustain (83), test_sat_pwm_anchors (67), test_sat_pwm_override (84), test_sat_rule15_hf_pwm_state_3151 (8): PASS. test_sat_tolerance_band.py failed at first (compile error: its harness shares TICK_STUBS from this test file and the new helper chain needs satGetEffectiveHeatingSource); fixed by keeping a shared stub in TICK_STUBS and swapping in the real mapper only inside this file build(); then 30 tests OK. python evaluate.py --quick on the staged state with the bump: 111 checks, 104 passed, 0 warnings, 0 failed, 7 info, health 100.0 percent. Bump: bin/bump-prerelease.sh beta.610 to beta.611 (57 files updated, stacked on the TASK-3340 commits, which carry beta.610, so no two commits share a label). The full test sweep on this tip is still to be run before any push.

2026-12-12 otgw-dev, NOT VERIFIED and open: no esp32-combo build of this tip (AC3 build part waits for the coordinator slot), no bench run (AC4 belongs to otgw-bench-tester), no heat pump unit behaviour, no OT-Direct run; ADR-343 acceptance is AC5 (coordinator). Docs: the narration line in docs/sat/field-run-recipe-2.0.0.md row 3 still names 180 s; the live string is now Heating pause waits for the 180 s minimum burn (gas boiler, hybrid, AUTO) or the 600 s variant (heat pump) (otgw-docs). ADR-250 and ADR-253 need no amendment (the architect read: their text already limits the wait to the stop edge). Push order after the bench OK: TASK-3340 first, then this lane.

2026-12-12 otgw-dev, RESTACK for the stacked build (coordinator order 2026-12-12): rebased onto the TASK-3340 commit 558525d47 (AC4 with option B, banner beta.610) on origin/dev d6fb20767; this commit keeps beta.611. The real changed lines are the same as in the commit before the restack (242 lines on both sides, compared with the banner lines and updated_date left out). Old tip: branch bak/task-3422-pre-restack-31828be24. Host tests only, nothing built or benched, not pushed.

Restack evidence on the stacked tree: tests/test_sat_cold_cut_min_burn.py Ran 25 tests, OK; the same file against the SATcontrol.ino of the parent commit (OTGW_SAT_INO): Ran 25, FAILED failures=13, the same 13 as before the restack. Neighbours all OK: test_sat_tolerance_band 30, test_sat_cold_hysteresis_source 4, test_sat_diag_events 18, test_sat_hp_pwm 35, test_sat_loop_branches 18, test_sat_max_tset 38, test_sat_overshoot_sustain 83, test_sat_pwm_anchors 67, test_sat_pwm_override 84, test_sat_rule15_hf_pwm_state_3151 8. python evaluate.py --quick: 111 checks, 104 passed, 0 warnings, 0 failed, 7 info. Still owed on the final tip: the full run_tests sweep and a re-run of tests/test_sat_cold_cut_min_burn.py.

2026-12-12 otgw-dev, RESTACK again, now onto the TASK-3340 commit cb8f48d47 on origin/dev eec7aa60b (register entry 663, option B of TASK-3340, landed on dev; the 3340 commit cites it and was restacked for that, 3422 follows it). The commit hash 558525d47 named in the restack note above is superseded. Banner beta.611 unchanged, the real changed lines are the same as before this second restack. Old tip of the first restack is not kept as a branch; the pre-restack tip is bak/task-3422-pre-restack-31828be24. Re-run on this tip: see the report to the coordinator and the next note. Not pushed, not built, not benched.

Moved to In Review 2026-12-17 under Robert's rule (interactive 08:45): code landed on dev as 569cf1a7c (band stop waits 600 s of burn for a heat pump; test_sat_cold_cut_min_burn); open ACs wait for: AC3 the gates and the esp32-combo build log, AC4 the bench by the bench-tester, AC5 ADR-343 accepted by the coordinator after Robert's release call. Not re-run today.

2026-12-24, judged by otgw-dev by reading code, logs, ledgers and notes; no test was run again for this.
Ticked:
- AC3 "evaluate, bump, build": commit 569cf1a7c carries beta.611. It is in build 767 (6b7404298): build.log says "esp32-combo SUCCESS" and "Build completed successfully!", evaluate-quick.log says 0 failed. Both in OTGW-field-data/_builds/artifacts-767-6b7404298/. The log of the first build (628) is gone; its ledger line says exit 0.
- AC5 "ADR-343 is accepted": Accepted 2026-12-17, Robert's words in its status history: "Ja, accepteer na Opus-lezer".
Still open: AC4, bench.

2026-12-25 otgw-docs, evidence opened and read back. Bench by otgw-bench-tester on bench unit .76 (OTGW32 without PSRAM), 2.0.0-beta.895+ede7828, ledger of that build. Both halves in the SAT simulation, continuous mode.
- Heat pump: last CH=1 at +590 s, CH=0 at +600 s after the flame, the narration names 600 s, then a pause of 600 s (OTGW-field-data/bench-76/2026-12-25/tri/sat/sat895.out, ledger 15:49).
- Gas boiler: CH=0 at +180.0 s through the band, the narration names 180 s (OTGW-field-data/bench-76/2026-12-25/tri/sat_round2.out, ledger 16:35). The first gas run of that afternoon failed as a test: the cold cutoff ended it at +120 s.
Limit: a simulated boiler. The commands of SAT stay off the bus; the proof is the command that SAT gives in the telnet log.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A heat pump now burns at least 600 s before the tolerance band stops it; a gas boiler, a hybrid and AUTO keep 180 s. Code: 569cf1a7c, public since then and in beta.895.
#1, #6, #7: tests/test_sat_cold_cut_min_burn.py, red on the old source (13 of 25 fail), green on the fix, and wrong versions are noticed.
#2: the comments are corrected in the same commit.
#3: evaluate 0 failed and the build log of build 767.
#4: bench on .76, beta.895: CH=0 at +600 s for a heat pump and at +180.0 s for a gas boiler (OTGW-field-data/bench-76/2026-12-25/tri/sat/sat895.out and sat_round2.out).
#5: ADR-343 is Accepted since 2026-12-17.
Full test run on beta.883 (240132f1c), OTGW-field-data/_evidence/cand-883/result.txt: the test files of this task are green. The file runs 51 tests now. The task has no Definition of Done list; the PR checklist was used instead. The field run recipe named only 180 s; that is corrected.
Not tested: a real boiler or heat pump. The bench used the SAT simulation, so the commands stayed off the bus.
<!-- SECTION:FINAL_SUMMARY:END -->
