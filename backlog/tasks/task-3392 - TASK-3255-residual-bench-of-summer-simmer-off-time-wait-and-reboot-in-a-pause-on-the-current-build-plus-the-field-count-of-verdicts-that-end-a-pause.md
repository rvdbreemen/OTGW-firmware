---
id: TASK-3392
title: >-
  TASK-3255 residual: bench of summer simmer, off-time wait and reboot in a
  pause on the current build, plus the field count of verdicts that end a pause
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T22:10:04Z'
updated_date: '2026-12-22T23:39:50Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1324000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3255 (SAT PWM pauses through a full heating-off and resumes after its off time; ADR-323 Accepted, release 2.0.0). TASK-3255 was closed by Robert's words 'Push taak TASK-3255 naar done, zodra het kan.' (interactive 23:08, relayed by the coordinator) with AC7 not met. This task keeps the open part alive under Robert's decision that the high SAT tasks gate stable (2026-12-10 22:35, 'SAT-taken wel gating'). Open bench items, from the TASK-3255 notes: on .76 beta.540+1afa098 only the cold cutoff with a 140 s flame and a reboot inside a pause were shown; NOT shown: summer simmer, the off-time wait (that run had duty 1.00 and pwm_off 0 s), OT-link-lost-after-pause, flash writes counted per heating-off (only flag polling). Finding: with a flame of 180 s or more at the pause, the flame-off verdict 'cycle underheat_pwm' runs satCycleApplyEndOfCycle (SATcycles.ino:1036-1047) 70 ms after the pause and switches to continuous, which is 5.1.0 behaviour per the architect's read; skipping that verdict needs Sergeant D (Q-PWMPAUSE1b). The field count of how often that verdict ends a pause is written in the TASK-3255 notes (otgw-architect, 2026-12-04 19:3x).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Bench by otgw-bench-tester on the current build (githash and ledger line quoted): summer simmer pause, the off-time wait with a duty below 1.00 and pwm_off above 0 s (the earlier run had duty 1.00 and pwm_off 0 s), and a reboot inside a pause; narration and /sat_pwm_state.json quoted for each
- [x] #2 Same build: the OT-link-lost-after-pause case and the flash writes counted per heating-off from the device, not only by polling the flag
- [x] #3 Field count on real-boiler captures (not bench or simulation data), method as in the TASK-3255 notes: per pause the burn before it, keep burns of 180 s or more, the cycle verdict at the flame-off (UNDERHEAT_PWM against the others), whether 'Control mode: continuous (the last PWM cycle stayed under the setpoint, PWM ended)' follows within 1 s, and the tail cross-check; the decision line and the noise floor are written down before the count; unit-hours and number of pauses are quoted
- [x] #4 Q-PWMPAUSE1b goes to Sergeant D through BlueFlame, one question per message, only if the count passes the decision line; his answer is recorded in the register before any code, and a task for a behaviour change follows only from it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 recorded by otgw-docs from the coordinator's report (counts NOT re-run by otgw-docs): field count of PWM pauses is done, verdict INSUFFICIENT DATA. The decision line was fixed before the run: more than 1 in 4 pauses with burn >= 180 s ending in continuous, pooled, >= 3 testers and >= 20 pauses, then Q-PWMPAUSE1b. Result: 6 remote-telemetry units on builds 558 to 584 (all with the narration strings), 46 pauses, 4 with burn >= 180 s (3 units), 0 of 4 ended in continuous; all 46 are cold-cutoff pauses; 0 'PWM ended' lines in all narration. Tester capture folders excluded (all older than beta.540 or no data). Caveats: lost-item reports on every qualifying pause (counts same with and without), coverage gaps up to 54 h on three units, unit owners not known to be distinct, one burn (8 Dec) without a verdict line. Evidence files are local to the coordinator (t3392/ output.md, aggregate.txt, t3392_count.py); no unit ids in this note. No question to Sergeant D follows; recount when more post-beta.540 pauses exist. No AC ticked, status unchanged.

Waiver AC3 (Robert, interactive 12:25): "taak 3392: afsluiten" for "Field count on real-boiler captures (not bench or simulation data), method as in the TASK-3255 notes: per pause the burn before it, keep burns of 180 s or more, the cycle verdict at the flame-off (UNDERHEAT_PWM against the others), whether 'Control mode: continuous (the last PWM cycle stayed under the setpoint, PWM ended)' follows within 1 s, and the tail cross-check; the decision line and the noise floor are written down before the count; unit-hours and number of pauses are quoted"

Waiver AC4 (Robert, interactive 12:25): "taak 3392: afsluiten" for "Q-PWMPAUSE1b goes to Sergeant D through BlueFlame, one question per message, only if the count passes the decision line; his answer is recorded in the register before any code, and a task for a behaviour change follows only from it"

2026-12-11 otgw-docs, on the coordinator's order: context of the two waiver lines above. Robert, interactive 12:25, typed in the coordinator chat, exact words relayed by the coordinator: 'taak 3392: afsluiten'. Reading by the coordinator (not Robert's words): close the field count now, option B of the question draft D2; this covers AC3 and AC4 only. AC1 and AC2 are the bench ACs for the bench-tester and are NOT covered by his words; they stay open, so this task is not Done by the waivers alone. Risk that stays: how often a PWM pause ends in continuous after a long burn is unknown. The count of 2026-12-11 (note above, not re-run by otgw-docs) found 46 pauses on 6 units, 4 with a burn of 180 s or more, 0 of those 4 ended in continuous, all 46 were cold-cutoff pauses; that is below the decision line (INSUFFICIENT DATA). The fallback is continuous mode, as before TASK-3255 (ADR-323). Follow-up: TASK-3410 (recount, milestone 2.1.0). Known issue for the stable notes (TASK-1740 AC8), proposed sentence for the notes draft, which the comms session owns: 'When SAT pauses its on/off cycling (PWM) at a cold cutoff after the flame has burned for 180 seconds or more, it may end the pause by returning to continuous mode, as it did before the pause was added. In the 46 pauses counted so far on 6 units, 4 had such a long burn and none of them did this, but four cases are too few to say how often it happens; the count is repeated when more data exists.'

2026-12-22, otgw-dev, beta.750 (AC2, Robert's choice 'Instrument-build met logregel', interactive 22:19, relayed by the SAT session): satSavePwmEnabled() is the only writer of /sat_pwm_state.json (callers satPwmPauseOnHeaterOff() and satPwmSaveStep()). It now logs one telnet line per write: 'SAT: PWM flag saved to flash (pwm=N)'. A failed open logs 'NOT saved, file open failed' once (the loop retries on every pass), a short write logs 'NOT saved, K of 9 bytes written'. An unchanged value writes and logs nothing. No counter; the note bit shares the byte of the old bool. The write, its order and its conditions are unchanged. The line needs the SAT debug flag (on by default).

Proof on the host: tests/test_sat_pwm_flag_log_3392.py, 4 tests, all 4 red on 051fa5f40 and green with the change. Green too: restore_narration_3178 (3, one stub added), slave_lowload (12, one stub renamed), exit_resets_3151 (6), pause_3260 (7), pause_3255 (13). Not proven: the firmware build, static RAM and the line on a unit.

2026-12-22 22:19 (Robert, interactive, option chosen: 'Akkoord, alle drie (Recommended)'): AC3 rewritten from real-boiler captures to remote telemetry read back as a field row in TASK-3482; the task goes to In Review after the bench ACs and a public beta. AC4 text unchanged, re-added only to keep its number. Same answer round, AC2: he chose 'Instrument-build met logregel': beta.750 (2960171a8) logs 'SAT: PWM flag saved to flash (pwm=N)' on telnet after every real write; no counter (static RAM).

2026-12-22, Robert, interactive, 23:00, on the question which of his two decisions of today governs AC3: 'Waiver van 12:25, taak Done (Recommended)'. So the waiver of 12:25 ('taak 3392: afsluiten') governs AC3 and AC4. Waived: the field count on real-boiler captures with enough data (AC3) and the question to Sergeant D that depends on it (AC4). Risk that stays: the count of 2026-12-11 had too little data (46 pauses, 4 with a burn of 180 s or longer, 0 of 4 ended in continuous), so how often a pause ends in continuous in real houses is not known. Follow-up: TASK-3410 (2.1.0); the remote-telemetry wording approved at 22:19 belongs there as its field row. AC1 and AC2 wait for the bench run on beta.750 (log line 'SAT: PWM flag saved to flash').

Correction 2026-12-22 23:1x: AC3 has its original text back and is ticked as waived; the remote-telemetry wording of 22:19 is not an AC of this task any more and moves to TASK-3410.

Waiver AC3 (Robert, interactive 23:00): "Waiver van 12:25, taak Done (Recommended)" for "Field count on real-boiler captures (not bench or simulation data) ... unit-hours and number of pauses are quoted". The 12:25 words ('taak 3392: afsluiten') are quoted from the question he answered and from the earlier note of this task; the coordinator did not find them in today's transcripts. Risk that stays: the count of 2026-12-11 had too little data (46 pauses, 4 with a burn of 180 s or longer, 0 of 4 ended in continuous). Follow-up: TASK-3410.

Waiver AC4 (Robert, interactive 23:00): "Waiver van 12:25, taak Done (Recommended)" for "Q-PWMPAUSE1b goes to Sergeant D through BlueFlame, one question per message, only if the count passes the decision line". Risk that stays: none beyond AC3, the count did not pass the decision line, so no question follows. Follow-up: TASK-3410.

2026-12-22 23:23: the SAT run on 16e6e0871 found one red file from the log line commit 2960171a8: tests/test_sat_flow_missing_handback_3036.py did not compile (t.cpp(661) error C2440, cannot convert from void to size_t), because satSavePwmEnabled() reads the byte count of f.print() since beta.750 and the File stub of tests/test_sat_restart_quiet.py returned void. Tests-only fix: the stub returns size_t. Before: Ran 15, failures=1, skipped=11. After: Ran 15 tests OK. No firmware change.

Correction 2026-12-22 23:25 to the lines added today: the 12:25 words 'taak 3392: afsluiten' are Robert's of 2026-12-11 (interactive 12:25, see the otgw-docs note of 2026-12-11 above), not of today. My question to him at 23:00 wrongly called both decisions 'vandaag'; read every '12:25' in today's lines as 2026-12-11 12:25. The sentence that the coordinator did not find the words in today's transcripts follows from that wrong date and is withdrawn. His choice at 23:00 ('Waiver van 12:25, taak Done (Recommended)') stands; the coordinator tells him the right date so that he can object. The notes are append-only through the CLI, so the earlier lines are corrected here and not rewritten.

2026-12-22, build per bench part (coordinator's ledger lines, not measured by me): shown on beta.745 (4984436b4) on .63: pause by closed valves, summer pause, reboot inside a pause (back in continuous, flag 0, entry 594). Why these hold for beta.750 (16e6e0871): git diff 4984436b4 16e6e0871 on SATcontrol.ino has no hunk inside satPwmPauseOnHeaterOff() or satPwmResumeAfterHeaterOff(). Changed around them: satSavePwmEnabled() (log line and byte count, same write), the keepPwm path of satDisable(), satOtLinkStep() (passes keepPwm, TASK-3426) and satRestartStep() (a fault clears the flow flag). What does NOT carry over from 745: the link loss after a pause, because satOtLinkStep() changed; it needs the beta.750 run on .63. Still open on the bench: the off-time wait with an off time above 0 s (on 745 the resume had duty 0.97 and off 0, so nothing was shown), the flash writes (the log line exists only since beta.750), the link loss after a pause. The coordinator ordered one short run on .63 with beta.750 for these three.

Correction 00:19: the note above names .63 for the beta.745 parts (taken from a relayed line). The ledger OTGW-field-data/_builds/2.0.0-beta.745+4984436.md line 2026-12-22 23:43 says .76: valves-closed pause, summer simmer pause and the reboot inside that pause were shown on .76 with beta.745.

AC2 ticked for the bench-tester on its message of 2026-12-23 00:39 (the bench-tester decides the evidence, the keystroke is mine, agreed by the coordinator); typed at 00:39. Ledger OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md line 2026-12-23 00:39: .63, PIC path, replay, beta.750, 00:22 to 00:27: PWM paused by heating off (flag pwm=0, one 'PWM flag saved to flash' line); replay stopped: 'no boiler reply for 30 s' hand-back, flag stays 0, no flash write; replay back: 'boiler reply seen again, SAT resumes', no write; heating on: 'PWM resumes (heating on)', flag 1, one write; control_mode 2 before, during and after. With the fault pause of the 00:30 line: one pwm=0 and one pwm=1 write per heating-off, no repeats; the writes are counted from the device's own log line (new in beta.750), not by polling the flag. Evidence bench-76/sat-2026-12-22/u63b/pL.out and r3392_L_telnet.local. Limits: 1 run each, replay, no boiler. AC1 stays open: the off-time wait with a duty below 1.00 is still running on the bench.
<!-- SECTION:NOTES:END -->
