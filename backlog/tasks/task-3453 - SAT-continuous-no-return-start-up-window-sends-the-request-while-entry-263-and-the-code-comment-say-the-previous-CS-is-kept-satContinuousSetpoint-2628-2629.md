---
id: TASK-3453
title: >-
  SAT continuous no-return start-up window sends the request while entry 263 and
  the code comment say the previous CS is kept (satContinuousSetpoint
  :2628/:2629)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T06:52:57Z'
updated_date: '2026-12-23T06:43:44Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
ordinal: 1368000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the ADR-332 second reader (2026-12-16). At origin/dev b600c9e57 satContinuousSetpoint (SATcontrol.ino:2624) in the no-return start-up window (no return temperature and not yet a no-return boiler, :2629) returns satApplyContinuous(pidOutput, previousCS), and that function returns pidOutput as soon as the flame is off (:2583-2584). The comment at :2628 says it keeps the previous CS, as the PWM start does (:1741). Register entry 263 (maintainer decision, 2026-11-04) says the flame-off hold keeps the previous CS in that window, as thermo-nova 7beaaf5 heating_control.py:392-395. Entry 263 does not say whether it covers the continuous mode. Decision needed first: does entry 263 cover continuous? If yes, the code is a bug; if no, the comment is wrong. Related: ADR-332 OQ5, ADR-305.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert decides whether register entry 263 covers continuous mode; his answer is quoted in the notes
- [x] #2 The Context of ADR-332 no longer leaves the question open (docs)
- [x] #3 The comment in satContinuousSetpoint() no longer says the previous CS is kept in the no-return start-up window (src, next firmware commit after beta.750)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN only, no code. 1. Ask Robert (entry 263 is his decision) whether entry 263 covers the continuous mode, through the coordinator by DM. 2. If yes: change :2629 to keep previousCS (the same value the PWM branch keeps), host test on the real satContinuousSetpoint red on old code and green on the fix, check the 20 s flood (:1969-1971) and ADR-305 start sequence entries 344, 347, 348 for interaction. 3. If no: correct the comment at :2628 and the Context of ADR-332, no firmware behaviour change. 4. Either way record the decision in the task and the register if Sergeant D is involved.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16: Sergeant D answered Q-MINSP3 = A (register entry 672, Discord 1582683110045384735, a one-letter reply read as option A as worded): on the pre-flame paths without a start hold the CS is max(cold setpoint, user minimum start setpoint).

Effect on this task: entry 672 does not decide the continuous no-return start-up window. Entry 263 (maintainer decision: the previous CS is kept in that window) is not changed by it; whether entry 263 covers continuous mode (comment at SATcontrol.ino:2628, code sends the request at :2629) stays Robert's decision (ADR-332 OQ5).

If Robert decides entry 263 covers continuous mode, the previous CS is kept in the window and the minimum start setpoint floor of entry 672 does not apply there (branches 3 and 6 stay unfloored, ADR-332 Must Not). If not, the comment is wrong and the continuous no-return window falls under the floor of entry 672. Agent: Claude (otgw-architect), 2026-12-16.

Correction to the third note above (2026-12-16): its sentence that the continuous no-return window 'falls under the floor of entry 672' if entry 263 does not cover continuous mode is the architect's reading only, not a decision. Branches 3 and 6 (the no-return start-up windows) stay unfloored until Sergeant D says otherwise (ADR-332 Must Not). Do not implement a floor there from the notes. Agent: Claude (otgw-architect), 2026-12-16.

2026-12-22, Robert, interactive, 23:00, on the question whether entry 263 covers continuous mode: 'Nee, alleen PWM (Recommended)'. Read back by the coordinator. So the code is right and the comment is wrong: in the continuous no-return start-up window SAT sends the request with the pre-flame floor (SATcontrol.ino:2805-2807 at 16e6e0871, TASK-3563, entries 680 and 681), no firmware behaviour change. Q-CONTRET to Sergeant D is dropped by the coordinator. src is frozen for beta.750, so the comment correction goes into the next firmware commit and AC3 stays open until then.

AC2: Accepted ADRs are not edited, so the correction is the amendment note of 2026-12-22 under ADR-332 in docs/adr/README.md (after the Entries line of the ADR-332 item). AC3 open: comment in src, next firmware commit after beta.750.

01:20: commit c prepared as a local commit on branch lane/sat-c-751 (on fdbe41bae), not built, not pushed. Three comment lines in SATcontrol.ino, no code: :2802 in satContinuousSetpoint() now says the request goes out with the pre-flame floor and that entry 263 covers the PWM start only (entry 696); :2822 drops '(entry 263)'; :1326 names entry 263 with the PWM ON start only. Line count unchanged. The other 'keeps the previous CS' lines (:1296, :1322, :1835, :1843, :2795, :3400) describe the PWM hold, the ON phase with protection off and a flame that lit without a recorded hold: other situations, left as they are. Bump beta.750 to beta.751 with bin/bump-prerelease.sh. AC3 is ticked only after the build of this commit in the coordinator's slot.

AC3 ticked 06:50. The comment in satContinuousSetpoint() at SATcontrol.ino:2802 in commit 8caa6aa87 reads: 'No return temperature yet at boot and not (yet) a no-return boiler: no hold; the request goes out with the pre-flame floor (entry 263 covers the PWM start only, entry 696)'; the words 'it keeps the previous CS' are gone from that branch. This is the next firmware commit after beta.750: beta.751, built: esp32-combo 2.0.0-beta.751+8caa6aa through build.bat, 06:38:29 to 06:49:27, rc 0, 'esp32-combo SUCCESS 00:06:55.153', .ino.bin 2332032 B sha256 9b35401272fa, static internal RAM 241315 B (delta +0 against beta.750); ledger OTGW-field-data/_builds/2.0.0-beta.751+8caa6aa.md lines 2026-12-23 06:50. src differs from 16e6e0871 in three comment lines and the version strings only. Not flashed, not benched: no behaviour changes.

2026-12-23: public in 2.0.0-beta.750, 2026-12-23 07:03 (the behaviour; the comment commit of this task is in beta.751, not in 750). No acceptance criterion ticked from this.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Register entry 263 covers the PWM start only, not continuous mode (Robert, interactive 2026-12-22 23:00: 'Nee, alleen PWM (Recommended)'; entry 696). AC1: his answer is quoted in the notes. AC2: the Context of ADR-332 no longer leaves the question open: amendment note under the ADR-332 item in docs/adr/README.md (the Accepted ADR file itself is not edited), commit 9cde3ecdd. AC3: the comment in satContinuousSetpoint() (SATcontrol.ino:2802) now says the request goes out with the pre-flame floor and no longer that the previous CS is kept; two neighbouring comment lines (:1326, :2822) follow the same decision. Commit 8caa6aa87 = beta.751, comments only, built: esp32-combo rc 0, .ino.bin 2332032 B sha256 9b35401272fa, static RAM 241315 B (delta 0), ledger 2.0.0-beta.751+8caa6aa. No code changed, so no test, bench or flash was run for this commit; the six other 'keeps the previous CS' lines describe other situations and stay.
<!-- SECTION:FINAL_SUMMARY:END -->
