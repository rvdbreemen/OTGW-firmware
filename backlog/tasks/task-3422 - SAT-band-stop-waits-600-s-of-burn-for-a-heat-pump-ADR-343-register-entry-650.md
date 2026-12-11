---
id: TASK-3422
title: >-
  SAT band stop waits 600 s of burn for a heat pump (ADR-343, register entry
  650)
status: To Do
assignee: []
created_date: '2026-12-11T20:35:05Z'
updated_date: '2026-12-11T21:25:32Z'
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
- [ ] #1 satBandWaitsForMinBurn() (SATcontrol.ino:1447) holds a band stop for max(satGetMinOnTimeSec(), 180 s) of CH burn in both branches, PWM and continuous: heat pump 600 s, gas boiler, hybrid and AUTO 180 s (ADR-343, register entries 650, 188, 197); a host test on the real function and the real band block, red on the old code and green on the fix, shows a heat pump keeps CH=1 at 599 s and sends CH=0 at 600 s in PWM and in continuous mode, and a mutant that drops the heat pump figure turns it red
- [ ] #2 The stale comments are fixed: SATcontrol.ino:1537 ("180 s for every source (pwm.py:53)") and the comment above satBandWaitsForMinBurn() (:1444-1446, "lasted 180 s") say 180 s for gas boiler, hybrid and AUTO and 600 s for a heat pump; comment text only
- [ ] #3 python evaluate.py --quick shows no new FAIL; the commit carries its own prerelease bump (bin/bump-prerelease.sh); an esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [ ] #4 Bench run by otgw-bench-tester on that esp32-combo build: it flashes, checks the unit reports the githash, chooses and runs the tests, records the result as a line in the build ledger and ticks this AC itself
- [ ] #5 ADR-343 is accepted by the coordinator through adr accept after Robert's release call and the AC1 host test; the guideline-level sentence in its Status line goes away only through that accept
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order, 2026-12-11. Citations were opened at origin/dev df657ed44. ADR-343 acceptance waits for Robert's release call and the AC1 host test; the coordinator accepts it through adr accept. The existing source check that only the band calls the two helpers (tests/test_sat_cold_cut_min_burn.py) must keep passing.

Release decided: Robert chose 2.0.0 for this change on 2026-12-11 (interactive, 22:18, the coordinator's stamp), recorded as register entry 654; it is his release decision only, the behaviour stays Sergeant D's entry 650. ADR-343 OQ1 (release) is answered by entry 654; OQ2 (acceptance after the AC1 host test passes old versus fix) stays open and is the coordinator's, AC5. Entry 654 also records that a hybrid keeps 180 s (entries 188 and 197), as ADR-343 says. Not built, no AC ticked; code facts at origin/dev 61a046583: satGetMinOnTimeSec() SATcontrol.ino:511-514, satBandWaitsForMinBurn() :1447-1452, PWM_HEATER_STARTUP_MS :1257.
<!-- SECTION:NOTES:END -->
