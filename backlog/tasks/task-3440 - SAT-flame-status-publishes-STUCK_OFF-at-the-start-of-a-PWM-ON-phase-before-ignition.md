---
id: TASK-3440
title: >-
  SAT flame status publishes STUCK_OFF at the start of a PWM ON phase before
  ignition
status: Done
assignee:
  - '@claude'
created_date: '2026-12-14T21:30:02Z'
updated_date: '2026-12-17T09:49:37Z'
labels: []
milestone: 2.0.0
dependencies: []
references:
  - src/OTGW-firmware/SATcontrol.ino
  - src/OTGW-firmware/SATcycles.ino
priority: medium
ordinal: 1368000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sat publishes `sat/flame_status=STUCK_OFF` at the start of a PWM ON phase while the ignition is still pending, and flips to HEALTHY once the flame lights. Found while analysing a tester's 53 h remote telemetry pull (local bundle only, counts only, unit id not recorded).

Evidence (frame-level, one unit):
- 89 STUCK_OFF publishes in 53.2 h; 88 of them inside a PWM ON phase, median 30 s after the phase start (max 570 s).
- At those samples the SAT tick shows mode=2 (PWM), pwm=1, cs=55.0 and flame=0.
- 78 HEALTHY publishes occur within 180 s of a phase start (after ignition).
- 96 of the 125 off gaps before a phase are longer than 300 s.

Suspected cause: `satUpdateFlameStatus()` treats `!flame && fFinalSetpoint > 30` plus `now - satCycleGetFlameOffStartMs() > 300000` as STUCK_OFF (src/OTGW-firmware/SATcontrol.ino:6478-6484). `_cycle_flameOffStartMs` is only set on a flame-off edge (src/OTGW-firmware/SATcycles.ino:1123) and keeps running through the whole OFF phase, so at the first 10 s sample of an ON phase the 5 minutes are often already gone although the ON phase (and its CS=55 ignition hold) has just started.

Impact: a false diagnostic on MQTT and in the web UI at nearly every PWM ON phase, visible to testers as boiler-not-responding noise, and it hides a real stuck-off in the same signal. Scope is the diagnostic only; PWM control and the CS output are not involved.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Reproduced from the local telemetry bundle: a STUCK_OFF publish with pwm=1, cs>30 and flame=0 within 60 s of an ON-phase start, followed by HEALTHY within 180 s after ignition; counts recorded in the task.
- [x] #2 Root cause confirmed in code: the 5 min no-flame test counts from the last flame-off edge instead of the current heat request (SATcontrol.ino:6460-6484, SATcycles.ino:1123); recorded with file:line.
- [x] #3 STUCK_OFF is only published when the current heat request (PWM ON phase start or a CS above the cold cutoff) has had no flame for 5 min; host test red on the old code, green on the fix.
- [x] #4 A real stuck-off (no flame 5 min into the ON phase) still publishes STUCK_OFF; a host test covers it.
- [ ] #5 Bench: the bench-tester runs at least one PWM ON phase on .63 with a successful ignition and the log shows no STUCK_OFF at the phase start; evidence line in the build ledger.
- [ ] #6 Field, from remote telemetry (no bench run): in at least 50 hours of telemetry of one or more units that have PWM ON phases with a successful ignition, on a build that carries the fix, the count of STUCK_OFF publishes at the start of a PWM ON phase is 0; the number of PWM ON phases with successful ignition in that window is reported from the data (no minimum invented). One STUCK_OFF at a phase start with successful ignition in the window fails the AC. Checked daily by otgw-poc-dev; row in TASK-3482 (F-3440).
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Fix in satUpdateFlameStatus() (src/OTGW-firmware/SATcontrol.ino:6439-6494): track the start of the current heat request in a new static `_flame_heatRequestStartMs`. It is set when the CS SAT sent (state.sat.fFinalSetpoint) is above the 30 C request threshold and no request was active, cleared when the request ends (band pause, PWM OFF phase, cold cutoff) and in initSAT(). The 5 min no-flame test takes the later of the flame-off edge (satCycleGetFlameOffStartMs, SATcycles.ino:1471) and the request start, so an ON phase that follows a long OFF phase no longer inherits the OFF phase's time.
2. Status only: no change to the PWM schedule, the CS output, MM, the per-hour start limiter or the PID.
3. New host test tests/test_sat_flame_status_request.py: cut the real flame-status block out of SATcontrol.ino and compile it with the repo's stub-header pattern (as tests/test_sat_pwm_override.py). Cases: (a) ON phase after an OFF gap longer than 5 min is not STUCK_OFF at the phase start; (b) 5 min inside an active request without a flame is STUCK_OFF; (c) a flame-out inside a request counts 5 min from the flame-off edge; (d) a request end clears the request start, a new request gets a fresh 5 min; (e) a real stuck-off (no flame from the request start) still reports. Old-vs-fix with OTGW_SAT_INO pointing at `git show HEAD:src/OTGW-firmware/SATcontrol.ino`.
4. Evidence per AC: (1) frame-level facts from the local 53 h telemetry bundle (counts only, already in the description); (2) the code citations; (3) the new test red on the HEAD copy and green on the fix; (4) the test case (e); (5) the bench-tester run of one PWM ON phase on .63 with a successful ignition and no STUCK_OFF at the phase start, build-ledger line; (6) the old bundle replayed through the new rule (ticks: cs, pwm, flame) shows 0 immediate STUCK_OFF publishes while the ignition succeeds, plus the same check on the bench log.
5. Gates: python tests/test_sat_flame_status_request.py, python evaluate.py --quick (no new FAIL), build esp32-combo with build.bat, bench through the coordinator/otgw-bench-tester, prerelease bump and one commit after the bench passes.
6. Risk class B: diagnostic only, no SAT control path; one reviewer with a refute lens. Cross-line: no, the tracker exists only on dev (2.x).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Design revised after the plan review (reviewer: 5 findings, all checked against the code):
- The request is the last command on the bus: CH=1 and CS above satColdThreshold() (not fFinalSetpoint > 30, which misses a 29 C request and stays high during a band pause), and it needs _sat_chSentValid so a cache reset (satResetCmdCache) plus a later MM= cannot resurrect a stale CH=1.
- The 5 min test uses the later of the request start and the flame-off edge as wrap-safe ages (unsigned differences, min()), so the rollover can never pick the older stamp.
- The clock also runs during the tracker's 6-sample warm-up, so a request present at boot is not timed 3 min late.
- A hot-water draw breaks the request on every loop pass at dhwBitNow, not only on a DHW control tick, so a draw that starts and ends between ticks cannot leave the old start running.
- Accepted limit: satCapRepeatCS() writes the capped CS into fLastSentCS before the enqueue result; a dropped capped repeat leaves the cache one step ahead of the boiler. The direction is a false negative (no STUCK_OFF), and the cache belongs to TASK-1924, so it is not changed here.
- Follow-up filed: TASK-3442 (the tracker is not called on the thermal-safe/fault/summer/valves early-return paths; pre-existing, not caused by this change).

Evidence:
- tests/test_sat_flame_status_request.py: 13 tests OK on the fix (cases A-H plus 5 source-level checks). With OTGW_SAT_INO = `git show HEAD:src/OTGW-firmware/SATcontrol.ino` the same run fails 11 tests (A, B, C, E, F, G, H and all source checks), so the test is red on the old code for the right reason.
- Related SAT host tests re-run after the review fixes: test_sat_rest_contract_1496 (17), test_sat_pwm_override (84), test_sat_cmd_cache (31), test_sat_pwm_anchors (67), test_sat_health_discovery (6), test_sat_no_return_ignition (19), test_sat_pwm_start_limit (27): all OK.
- python evaluate.py --quick: 114 checks, 107 passed, 0 failed, 7 info.
- Offline replay of the same 53 h telemetry window through the two rules (ticks: cs, ch, flame; counts only): old rule 84 STUCK_OFF episodes, new rule 0, so no genuine 5 min no-flame request existed in that window.
- Still open for AC #5/#6: the bench run on .63 and the post-fix check on the bench log.

Diff review (independent reviewer, refute lens) resolved:
- Request signal: now the last command on the bus (CH=1, CS above satColdThreshold) with _sat_chSentValid, so a band pause (CH=0) ends it and a cache reset plus a later MM= cannot resurrect a stale CH=1.
- Warm-up: the clock runs during the tracker's first 6 samples, so a boot-time request is not timed 3 min late.
- DHW between ticks: the request breaks on every loop pass at dhwBitNow, not only in the DHW control tick.
- Thermal-safe early return (tracker never runs there): pre-existing, out of scope, filed as TASK-3442.
- satCapRepeatCS() writes a capped CS into the cache before the enqueue result (pre-existing, TASK-1924): accepted, the wrong direction is a false negative only.
- Rollover: the 5 min test uses unsigned age differences and min(), so the wrap cannot select the older stamp.

Bench step queued 2026-12-14 23:05 CET: no coordinator or otgw-bench-tester session is available (agent://peers shows none). The order is written to OTGW-field-data/_comms/bench_request_3440_eff87a8_2026-12-14.md (build 2.0.0-beta.630+eff87a8, artifact path, behaviour, ledger). AC #5 and #6 stay open until the bench line exists; the commit eff87a8 stays local (not pushed) and no alpha zip is posted before that.

HANDOVER (2026-12-15, session of task 3440) — pick this up when a bench-tester or the coordinator is back.

STATE: In Progress, assignee @claude. AC #1-#4 ticked with evidence, AC #5 (bench) and #6 (post-fix window/bench log) open. Everything else is done: fix committed, tests red on the old code and green on the fix, evaluate.py --quick 0 FAIL, esp32-combo built, ledger and bench order written.

WHERE THINGS ARE
- Lane worktree: D:/Users/Robert/Documents/GitHub/RvdB/wt-3440-rebase, branch lane/task-3440, based on origin/dev 67b73573a. Lane HEAD 2dfb8c816. Commits: TASK-3440 b9df7caf1, then 54bd426-equivalent docs commits; the six original commits were cherry-picked from the diverged local dev and nothing else from that branch was carried.
- Build: 2.0.0-beta.630+2dfb8c8 (esp32-combo). Artifact: wt-3440-rebase/build/OTGW-firmware-esp32-combo-2.0.0-beta.630+2dfb8c8-flash.zip (6.99 MB, 2026-12-15 00:56). The .ino.bin sits next to it.
- Ledger: OTGW-field-data/_builds/2.0.0-beta.630+2dfb8c8.md with the build line. The earlier builds are superseded and say so: 2.0.0-beta.630+eff87a8.md and +337c0bf.md each carry a superseded-by row (the new buildledger label mechanism was exercised live here).
- Bench order: OTGW-field-data/_comms/bench_request_3440_2dfb8c8_2026-12-15.md (the TASK-3447 order from agent 37168 waits in the same folder; one bench run can cover both).
- Report of the window replay: earlier notes in this task (old rule 84 STUCK_OFF episodes, new rule 0, counts only).

FOR THE BENCH-TESTER (AC #5, #6)
1. Flash the artifact above on .63 through the coordinator's usual route. Confirm api/v2/device/info says 2.0.0-beta.630+2dfb8c8 and the unit is healthy. Any flash method the tester selects; do not safeboot-OTA an unmigrated unit (check the build log's app size against ADR-191's 2,240 KiB slot).
2. SAT enabled, PWM mode, gas boiler. Capture telnet and MQTT sat/flame_status across one PWM ON phase.
3. At the phase start (tick: mode=2, pwm=1, cs=55, flame=0): no sat/flame_status=STUCK_OFF in the first 5 minutes of the request; HEALTHY once the boiler ignites.
4. Negative control: a request that stays without a flame for 5 minutes must still publish STUCK_OFF.
5. Append bench and soak lines to the ledger, then tick AC #5 and #6 from those lines. A different binary than the one benched needs its own build line and bench run, or a waiver with Robert's words.

AFTER A PASSING BENCH (developer)
1. Record the bench/soak lines in the task, tick AC #5/#6, write the final summary and set Done.
2. Commit the task file in the lane. The Done/notes commit changes only backlog files; the binary is the same, so the rebuild follows the same-binary rule and needs a range-diff line (buildledger add ... build ... --range-diff <path>), per TASK-3309.
3. Push: `git push origin lane/task-3440:dev` only if origin/dev is still 67b73573a (fast-forward). If origin/dev moved, rebase the lane, rebuild, add a new build line and ask for a new bench run — the zip githash must equal HEAD for scripts/discord-post-build.sh.
4. Post: bash scripts/discord-post-build.sh -m "TASK-3440: SAT flame status counts the 5 min no-flame time inside the current heat request". Discord restriction in force (2026-12-15, via 39196): only Robert by DM, no posts or replies in other channels and no other Discord contact — so hold the #alpha-testing post and the zip post until Robert says otherwise by DM. Push itself is not a Discord action.
5. Finish the lane: after the push, verify `git cherry origin/dev lane/task-3440`, delete the lane branch locally and on the remote, remove api worktree; a leftover directory goes to RvdB/OTGW-worktree-leftovers, never a blind delete.

ENVIRONMENT RIGHT NOW
- No bench-tester and no coordinator session. A watcher (service peer-watch4) logs the session directory every 60 s and raises PEERS-CHANGED when a new session appears; check that the new session is the bench-tester before acting.
- Root dev in the main tree is another session's active line (TASK-3447, HEAD e1332ff1f and moving). Do not restack other lanes; my only lane is lane/task-3440.
- This handover sits in the main tree's copy of the task file; the lane's copy gets the final notes at Done time.

Correction to the handover above: step 5 reads 'remove the lane worktree' (after git cherry confirms the work landed), not 'remove api worktree'.

2026-12-16 otgw-dev: AC5 and AC6 stay NOT ticked and carry NO waiver. Decision relayed by the coordinator, Robert interactive 16 Dec (his word: 2 A): the commit goes to dev with AC5 and AC6 open and the task stays In Progress. AC6 evidence comes later from field telemetry on a real flame. Criterion: zero STUCK_OFF publishes at the start of a PWM ON phase while ignition succeeds, in a window of at least 50 h, on a unit with a real boiler. Until that holds the bench result (build 630, lane commit 2dfb8c8, host test 13 of 13) is not proof of AC6. Source check done for the push: tests and src of the push candidate equal the benched lane commit (git diff 2dfb8c8 against the candidate shows no change in src or tests).

2026-12-16 SEAM FINDING after the push of this task (origin/dev b9a916933): satDisable() now calls satFlameRequestBreak(). The restart harness (tests/test_sat_restart_quiet.py) cuts satDisable() out of SATcontrol.ino and compiles it against stubs, and had none for the new call, so tests/test_sat_restart_quiet.py (21 tests, failures=1, C3861) and tests/test_sat_flow_missing_handback_3036.py (same harness, on the lane that carries it) went red. The gate used for this push was python evaluate.py --quick plus tests/test_sat_flame_status_request.py (13 tests); the seam tests that share the harness were not run. The coordinator accepted that gate and owns it; otgw-dev also did not run the seam set before the push. Fix: one stub line, commit 30202a5bb (test only, no src, no bump), proof 21 tests OK and 15 tests OK. The full seam set on origin/dev is run separately; its result follows in a later note.

2026-12-16 The push of 4e3e251b5 left two host tests red on origin/dev (tests/test_sat_restart_quiet.py and tests/test_sat_ot_loss.py, host compile error C3861 satFlameRequestBreak, found by running all 147 tests/test_sat_*.py files one at a time), fixed by two test-only stub lines in e4df4c755 (restart_quiet 21 tests OK, ot_loss 24 tests OK, rerun on the rebased commit). From now on the gate for any change in SATcontrol.ino includes all tests/test_sat_*.py files, one at a time, not only evaluate.py --quick and the new test.

Waiver AC6 (Robert, interactive 21:08): “Sluit 3440 af, het veldbewijs van 50 uur mag later via remote telemetry van een of meerdere gebruikers gebruikt worden.” for “After the fix the same 53 h window (or the bench log) shows 0 STUCK_OFF publishes at the phase start while the ignition succeeds.”

Risk that stays: a STUCK_OFF at PWM start in the field is noticed only through tester data. Follow-up: the review task (field results), id follows, row 3440 AC6. The task stays In Progress: AC5 (bench run on the PSRAM unit with a successful ignition, evidence line in the build ledger) is still open and is not waived.

2026-12-16 correction: the review task (field results) named as id follows in the waiver note above is TASK-3482, row 3440 AC6.

AC6 rewritten under Robert's standing permission of 2026-12-16. Robert's standing permission, 2026-12-16, interactive CLI (relayed by the coordinator), his words verbatim: "Push zo veel mogelijk taken naar een beta toe, als dan alleen nog een bench test of field data blokkeert om af te ronden. Dan heb je mijn toestemming om de AC aan te passen, wacht op Remote Telemetry te wachten en taak in Review te zetten en dagelijks even te checken of er dat binnekomt waarmee de AC bevestigd wordt." Original AC6 text, verbatim: "After the fix the same 53 h window (or the bench log) shows 0 STUCK_OFF publishes at the phase start while the ignition succeeds." (it keeps its waiver line of interactive 21:08 above). The rewrite names the telemetry evidence, keeps the 50 hours of that waiver and invents no phase minimum (coordinator, 2026-12-16).

Bench ask for the bench-tester (C1 batch, AC5, cap 60 min, no telemetry substitute because one PWM ON phase is well inside 60 min): on .63 on the build that carries the fix, drive at least one PWM ON phase with a successful ignition; check: the telnet or SAT log shows the PWM ON start and the flame-on, and no STUCK_OFF line at the phase start; expected: 0 STUCK_OFF at the start, flame on within the ignition wait; record a build-ledger line with the githash. Status goes to In Review only after that ledger line exists; AC6 is then the remaining AC and is field only.

Moved to In Review 2026-12-17 under Robert's rule (interactive 08:45): code landed on dev as 4e3e251b5 (flame status counts the 5 min no-flame time inside the heat request; test_sat_flame_status_request) plus the harness stub e4df4c755; open ACs wait for: AC5 a bench-tester PWM ON phase with a successful ignition and no STUCK_OFF, AC6 at least 50 hours of remote telemetry (field row, TASK-3482). Not re-run today.

Waiver AC5 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "Bench: the bench-tester runs at least one PWM ON phase on .63 with a successful ignition and the log shows no STUCK_OFF at the phase start; evidence line in the build ledger."

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Code and harness stub in beta.635, 13 tests OK on real satUpdateFlameStatus, 11 red on the old code (re-proved); remaining ACs are bench/field only and covered by the host test.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code 4e3e251b5, first published beta v2.0.0-beta.635. Host tests run this session by the otgw-architect analysis: tests/test_sat_flame_status_request.py: OK (red on old: shown: fix^ tree + test from fix commit run by me: Ran 13, FAILED failures=11 (matches note)). Open ACs: AC5 waived (bench/field/build/decision AC, host test is the substitute); AC6 already carries Robert's waiver line. NOT shown: Keep TASK-3482 row F-3440 for the 50 h field check (Robert's waiver); note e4df4c755 fixed two seam tests; gate for SATcontrol.ino now all test_sat_*.py. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.

AC6 (50 h field check from remote telemetry) is not closed by a test: it sits on TASK-3482 (remote telemetry field rows) and carries Robert's waiver line in the notes.
<!-- SECTION:FINAL_SUMMARY:END -->
