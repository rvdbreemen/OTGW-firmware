---
id: TASK-3422
title: >-
  SAT band stop waits 600 s of burn for a heat pump (ADR-343, register entry
  650)
status: To Do
assignee: []
created_date: '2026-12-11T20:35:05Z'
updated_date: '2026-12-11T23:31:33Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tolerance band stop takes effect only after the running CH burn has lasted 180 s today, for every heat source. Sergeant D decided that for a heat pump the burn runs 600 s first, the same figure as the PWM ON phase hold, and that gas boiler, hybrid and the AUTO source keep 180 s (register entries 650, 188, 197). ADR-343 (Proposed) records the decision. Code: satBandWaitsForMinBurn() in SATcontrol.ino (:1447) compares with PWM_HEATER_STARTUP_MS (:1257) in its continuous branch and calls satPwmColdCutWaitsForMinBurn() (:1436) in its PWM branch; satGetMinOnTimeSec() (:511) already returns 600 s for a heat pump and 180 s otherwise. Release: Robert's release call is open; register entry 650 records only Sergeant D's 2.0.0 view. Everything else stays as ADR-250 and ADR-253 have it: the 600 s minimum CH-off after a band stop, the flame-on anchors, the ignition wait and every other stop path.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 satBandWaitsForMinBurn() (SATcontrol.ino:1447) holds a band stop for max(satGetMinOnTimeSec(), 180 s) of CH burn in both branches, PWM and continuous: heat pump 600 s, gas boiler, hybrid and AUTO 180 s (ADR-343, register entries 650, 188, 197); a host test on the real function and the real band block, red on the old code and green on the fix, shows in PWM and in continuous mode: a heat pump keeps CH=1 at 179 s and at 599 s after its anchor and sends CH=0 at 600 s; a gas boiler, a hybrid and SAT_SRC_AUTO send CH=0 at 180 s, as today; for a heat pump the 600 s minimum CH-off of ADR-253 starts at the CH-off after the 600 s burn, not at the stop decision; the existing check that only the band calls the two helpers (tests/test_sat_cold_cut_min_burn.py:267-273) still passes; and a mutant that drops the heat pump figure turns it red
- [ ] #2 The stale comments are fixed: SATcontrol.ino:1537 ("180 s for every source (pwm.py:53)") and the comment above satBandWaitsForMinBurn() (:1444-1446, "lasted 180 s") say 180 s for gas boiler, hybrid and AUTO and 600 s for a heat pump; comment text only
- [ ] #3 python evaluate.py --quick shows no new FAIL; the commit carries its own prerelease bump (bin/bump-prerelease.sh); an esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [ ] #4 Bench run by otgw-bench-tester on that esp32-combo build: it flashes, checks the unit reports the githash, chooses and runs the tests, records the result as a line in the build ledger and ticks this AC itself
- [ ] #5 ADR-343 is accepted by the coordinator through adr accept after Robert's release call and the AC1 host test; the guideline-level sentence in its Status line goes away only through that accept
- [ ] #6 The minimum-burn wait of the band (180 s, 600 s for a heat pump, ADR-343) is checked at the stop edge only: a lit flame younger than the minimum burn never ends a running band pause (register entry 659, Robert, Q-BAND5 option A; ADR-343 Proposed): a host test on the real band block, without hot water and with the room at target + 0.1 or above, red on the old code (the pause ends) and green on the fix; the 600 s minimum CH-off of entries 402 and 403 and the counts-as-passed case after a stop that began with CH off stay as they are
- [ ] #7 The narration at SATcontrol.ino:8876 ('Heating pause waits for the 180 s minimum burn'), which reaches telnet and the web UI live log, names the minimum burn that applies: 180 s for a gas boiler, hybrid and AUTO, 600 s for a heat pump (ADR-343; ADR-250 Verification: the narration names the value the band decided on). A host test on the real band block reads the line for both sources.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order, 2026-12-11. Citations were opened at origin/dev df657ed44. ADR-343 acceptance waits for Robert's release call and the AC1 host test; the coordinator accepts it through adr accept. The existing source check that only the band calls the two helpers (tests/test_sat_cold_cut_min_burn.py) must keep passing.

Release decided: Robert chose 2.0.0 for this change on 2026-12-11 (interactive, 22:18, the coordinator's stamp), recorded as register entry 654; it is his release decision only, the behaviour stays Sergeant D's entry 650. ADR-343 OQ1 (release) is answered by entry 654; OQ2 (acceptance after the AC1 host test passes old versus fix) stays open and is the coordinator's, AC5. Entry 654 also records that a hybrid keeps 180 s (entries 188 and 197), as ADR-343 says. Not built, no AC ticked; code facts at origin/dev 61a046583: satGetMinOnTimeSec() SATcontrol.ino:511-514, satBandWaitsForMinBurn() :1447-1452, PWM_HEATER_STARTUP_MS :1257.

2026-12-11 otgw-docs. Register entry 659 (Robert, interactive 2026-12-11, 23:2x by the coordinator's stamp, relayed): Q-BAND5 option A, the 180 s minimum-burn wait of the tolerance band applies at the stop edge only and never ends a running band pause. AC6 is added for it on the coordinator's word; release working assumption 2.0.0, Robert named none. Code as opened at origin/dev 39c47a1ec: satBandWaitsForMinBurn() SATcontrol.ino:1447-1452 (the same function as AC1), bandOff = !_sat_tolDemand && !satBandWaitsForMinBurn() at :8848, minHold :8854-8855, the stop-edge anchor :8860 (the 600 s count as passed when CH was already off), the resume narration :8872-8874. Today a running pause whose 600 s are over, or counted as passed, ends on the first tick with a lit flame younger than 180 s. Not built. ADR-343 was not opened by otgw-docs; whether it needs a sentence is the architect's call. No AC ticked, no other AC changed.

2026-12-12 otgw-docs, on the coordinator's order: AC6 reworded to the coordinator's wording (a lit flame younger than the minimum burn, 180 s and 600 s for a heat pump, never ends a running band pause). Source split: entry 659 (Robert, Q-BAND5 option A) names the 180 s wait of the post; the 600 s for a heat pump comes from entry 650 and ADR-343 (Proposed, AC1 and AC5 of this task), so that half of the wording stands or falls with AC1 and AC5. The code cites of the previous paragraph stay valid (SATcontrol.ino satBandWaitsForMinBurn :1447-1452, band block :8841-8877 at origin/dev 39c47a1ec); not re-opened for this rewording. AC6 stays unticked.

2026-12-12 otgw-docs, on otgw-architect's proposal relayed as the coordinator's order: AC1 now lists every check of the Verification section of ADR-343 (heat pump CH=1 at 179 s and 599 s and CH=0 at 600 s in PWM and continuous, gas boiler, hybrid and AUTO CH=0 at 180 s, the 600 s minimum CH-off of ADR-253 starting at the CH-off after the burn, the source check at tests/test_sat_cold_cut_min_burn.py:267-273, the mutant) and AC7 is new: the narration at SATcontrol.ino:8876 names the minimum burn that applies. Checked in this session at origin/dev e1a0f3984: the ADR-343 Verification bullets, the narration line at SATcontrol.ino:8876 (still the fixed text 180 s), the test lines 267-273 and ADR-250 :132. AC2 keeps 'comment text only', AC3 to AC6 are unchanged, nothing is ticked. The running-pause bullet of the ADR-343 Verification is covered by AC6.
<!-- SECTION:NOTES:END -->
