---
id: TASK-3239
title: 'SAT self-tune ADR-319 unit 4: bench and multi-day field check'
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-03T22:35:38Z'
updated_date: '2026-12-23T06:44:13Z'
labels:
  - sat
  - self-tune
  - adr-319
  - bench
milestone: 2.0.0
dependencies:
  - TASK-3238
ordinal: 1237000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-319 unit 4 of 4, milestone 2.0.0. Bench by otgw-bench-tester (only it flashes): the v3 to v4 file migration on a unit with a stored window, restore after a reboot, and a boot without NTP (legacy path). Field: a capture of at least 5 days (self-tune on, one heating house) next to the 7-day advice, showing a sized step and the next 12 counted hours (thermal-lag risk, register entry 168).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Two parts (Robert, interactive 2026-12-22 22:19: 'Bench leest, hosttest schrijft'). Host test on the real code: the v3 file is dropped, v4 is written after the next decision and restored to the same state after a restart. Bench: a unit with a v4 file restores it after a reboot (bench line in the build ledger)
- [x] #2 Bench: a boot without NTP logs no_clock_legacy and steps 0.05 only
- [ ] #3 Field: a capture of at least 5 days with at least one sized step and the next 12 counted hours analysed; double steps (a second step in the same direction within 24 counted hours) counted and reported Read by the testers from remote telemetry and capture of their units, no bench run: TASK-3482 field row F4 (Robert, interactive 21:55).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, 2026-12-16, interactive 21:55: "Ik wil niet dat je 24uur soaks doet, dat doen de testers voor mij, met remote telemetry. Dus stop daarmee in AC's. Verder kort de ACs in naar 60min, en kijk wat er al gedaan is." AC3 (5 day capture) is read from remote telemetry and testers captures, never a bench run: TASK-3482 row F4. The description sentence on the 5 day capture says the same.

2026-12-22, for TASK-3483 AC15: the 7-day advice was removed in 2.0.0 (TASK-3483, ADR-352). Read the description and AC3 without the comparison next to the 7-day advice. The field capture is judged on the self-tune itself: the sized step, the next 12 counted hours and the double steps.

2026-12-22 otgw-dev-2, AC1 on the host (not ticked, the AC text is unchanged): tests/test_sat_curve_selftune.py, DayPartTune.test_e_v3_dropped_then_v4_written_then_restored_to_the_same_state. One file all the way on the real tuner and its glue: a v3 file is dropped at boot, the next counted hour writes v4, a reboot (a new process on the same file) restores 5 hours, and two hours later the file text, coefficient and reason equal those of a run without a reboot. Only the three flash calls are stubbed. The behaviour is on dev already, so there is no red run on old code; the red proof is by mutants of SATcontrol.ino.

Mutants, each run alone, each red on another assertion, green unmutated: (1) line 7995, the call of satTuneSaveWindow() after a counted hour skipped: 'no window file after the next counted hour'; (2) line 7570, version 3 written instead of 4: the v4 pattern does not match; (3) line 7597, version 3 accepted at boot: restored=1 instead of restored=0; (4) the pending-hours field k not restored: see the next line.

Mutant 4, line 7628, the pending-hours field k not restored: 'the window after a reboot differs from the window without one' (k is 4 after the reboot, 9 without it). So 4 of 4 mutants are red, each on another assertion; the unmutated run is green (1 test OK). One assert was added for mutant 1 (the file must exist), so that it fails on a clear message. Not proven on the host: LittleFS itself, a power cut during the write, a real boiler.

2026-12-22: AC1 text changed on Robert's choice (interactive, 22:19): the bench reads, the host test writes. Host part is proven: tests/test_sat_curve_selftune.py, DayPartTune.test_e_v3_dropped_then_v4_written_then_restored_to_the_same_state, commit 8b7f3e497, four mutants each red (SATcontrol.ino:7995 write skipped, :7570 version 3 written, :7597 version 3 accepted, :7628 field k not restored); whole file Ran 140 tests OK (skipped 1) on 2960171a8, my run 22:40. Bench part open: the 70 minute run on .76 that started 22:33.

AC1 and AC2 ticked for the bench-tester on its tick list of 2026-12-23 00:20 (the bench-tester decides the evidence, the keystroke is mine, agreed by the coordinator); typed at 00:19. AC1 bench half: ledger OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md line 2026-12-23 00:10, run F on .76 with beta.750 (00:03 to 00:10): v3 /sat_tune.json dropped ('SATTUNER restored=0'), a hand-made v4 file restored after a reboot ('SATTUNER restored=1', window_hours 1) and again after one more reboot; evidence bench-76/sat-2026-12-22/rF.out and rF_telnet.local. Limit: it proves the restore of a hand-made file only, not of a file the firmware wrote; the write is the host half (the host test on the real code, in the notes above). AC2: ledger OTGW-field-data/_builds/2.0.0-beta.745+4984436.md line 2026-12-22 23:43, NS run on .76 with beta.745, boiler side simulated: SATTUNED decision=lower reason=no_clock_legacy, SATTUNES 2.00>1.95 step=-0.05, no SATTUNEP line, 1 run; limit in the ledger line: it does not prove that a missing clock is the cause. The self-tune code has no change between 4984436b4 and 16e6e0871 that I know of; not checked by diff by me. AC3 stays open: field, at least 5 days, read from remote telemetry of a unit on beta.750 or later (TASK-3482 field row F4).

2026-12-23: public in 2.0.0-beta.750, 2026-12-23 07:03. No acceptance criterion ticked from this.
<!-- SECTION:NOTES:END -->
