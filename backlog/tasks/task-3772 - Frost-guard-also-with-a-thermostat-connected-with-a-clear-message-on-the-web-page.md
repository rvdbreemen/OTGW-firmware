---
id: TASK-3772
title: >-
  Frost guard: also with a thermostat connected, with a clear message on the web
  page
status: Done
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-23T17:44:14Z'
updated_date: '2026-12-31T00:05:00Z'
labels:
  - sat
  - firmware
  - webui
milestone: 2.0.0
dependencies: []
priority: high
type: feature
ordinal: 3731000
field_updated_at:
  status: '2026-12-30T23:57:02.171Z'
  assignee: '2026-12-26T09:17:58.479Z'
  content: '2026-12-31T00:03:47.069Z'
workflow_history:
  - at: '2026-12-23T17:44:57Z'
    status: To Do
  - at: '2026-12-24T18:36:48Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T13:29:20Z'
    checked: {ac: [7]}
  - at: '2026-12-27T04:27:20Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 6, 8, 9, 10]}
  - at: '2026-12-30T23:57:02Z'
    from: In Review
    status: Done
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23. 18:35: no room temperature from any source means no frost guard. 18:37: "De thermostaat als die aangesloten is telt wel degelijk mee." 18:41: "1. vorstbeveiliging, ja als de temperatuur lager dan 6C wordt, dan schakelt de vortbeveigliging in." (answer to: may the guard act while the thermostat is connected and asks for no heat). 18:42: "3. ja, 2.0.0 je moet er taken van mkaen ... voor de vorstbeveiliging met duidelijke melding op de webpagina dat de vorstbeveiliging ingeschakeld is." Today the guard acts only without a thermostat and reads only BLE and the external source (SATcontrol.ino:3007-3151, ADR-294, TASK-3021). The design is ADR-379 (Proposed, amends ADR-294); it changes register entries 460, 461 and 485. Code starts after Robert accepts ADR-379 and Sergeant D has had the notice.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With SAT off and a thermostat connected that asks for no heat, the guard sends CS=30 with CH=1 at a room of 6.0 C or lower and stops at 7.0 C; a test is red on the old code and green on the fix
- [x] #2 When the thermostat asks for heat, the guard lets go at once and the thermostat values reach the boiler
- [x] #3 The room temperature of the thermostat (MsgID 24, at most 5 minutes old) counts as a source next to BLE, MQTT and REST
- [x] #4 While the guard is active, the web page says clearly that frost protection is switched on, with the room temperature; before and after screenshots
- [x] #5 Without a valid room temperature the web page says that there is no frost protection and why
- [x] #6 Bench test on an OTGW32 and on a Classic with an S3 module, on the test broker
- [x] #7 ADR-379 is accepted by Robert, the register entry exists and Sergeant D has had the notice before the build
- [x] #8 When the guard is on and every room temperature becomes too old, it keeps heating for at most 6 hours after the last valid reading and the page warns; a new reading of 7 C or higher, or the thermostat asking for heat, ends it; a guard that is off never starts without a valid reading. Exception: when the user switches off the room sensor the guard uses, the guard stops at once (TASK-3771 AC9).
- [x] #9 The guard repeats CH=1 together with CS=30 about every 30 s, so a CH=0 from someone else does not leave the heating off while the guard is on; red on the old code, green on the fix
- [x] #10 A guard that is off never starts without a valid room temperature; during a boiler fault stop and in monitor mode the guard does nothing
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive, 2026-12-23 19:06: "Ja, neem beide voorstellen over in adr 379 en taak 3772." Read in SATcontrol.ino at deb2301e3: satFrostGuardStep returns false on NaN (:3029), so the guard stops when the reading gets too old; SAT_FROST_REPEAT sends only CS=30.0 (:3134), CH=1 is sent once at the start (:3126). Neither was reproduced on a unit.

From the coordinator, 2026-12-24 15:51: the time part of criterion 8 comes with TASK-3771. The warning on the page and the rest stay here. Criterion 8 is ticked only when both parts have their evidence.

From the coordinator, 2026-12-24 15:54: for the frost guard an external room temperature counts for 5 minutes, also when SATsensormaxage is longer (ADR-379 point 4). TASK-3771 builds this together with the 6 hours of point 8. The code is written, not compiled and not tested.

AC8 and a source that the user switches off: the 6 hours do not hold there, the guard stops at once. Robert, interactive in the coordinator session, read back 16:47 on 2026-12-24: "Meteen stoppen", on the question what the frost guard does when the user switches the external or the Bluetooth room sensor off while the guard heats. ADR-396 has this rule. Built and tested in TASK-3771, AC9.

AC8 has a new last sentence, the exception. Robert, interactive in the coordinator session, 20:06 on 2026-12-24: "Ja, uitzondering erbij (Recommended)".

2026-12-25 otgw-docs, evidence opened and read back. #7: ADR-379 is Accepted (Robert, interactive 19:18 on 2026-12-23: "Ja, accepteren (Recommended)"), register entry 699 exists in the version that dev points to, and the notice for Sergeant D was posted on 2026-12-24 at 13:54, before any build of this task; it says that it is not built yet. The other criteria are not touched: the code is not on dev.

2026-12-26, otgw-dev-2: taken over from lane-1x on the word of the coordinator. Their code is on a new local branch lane/task-3772-967 on top of the present dev; the earlier branches are not changed. Committed locally as 5b657a384, not built, not pushed. The tests have not run on the new base yet.

Evidence per criterion. #1 (With SAT off and a thermostat connected that asks for no heat), #2 (When the thermostat asks for heat), #3 (The room temperature of the thermostat): test_sat_frost_thermostat_3772.py, 16 of 16 red on beta.1001, green on the new code; test_ot_frost_hook_3772.py, 4 of 7 red, green on the new code. Host tests only: no bench unit has a thermostat. #4 (While the guard is active, the web page says clearly) and #5 (Without a valid room temperature): frost-protection-3772.test.mjs, 17 of 17 red on the old page, green on the new one; before and after screenshots; both seen on the bench. #6 (Bench test on an OTGW32 and on a Classic with an S3 module): the OTGW32 without PSRAM and the Original OTGW with an S3 module (with PSRAM), both PASS. #8 (every room temperature becomes too old): test_sat_frost_guard.py, test_no_room_temperature; the exception for a sensor that is switched off is TASK-3771 #9. Host tests only. #9 (The guard repeats CH=1 together with CS=30): test_ch1_goes_with_every_cs30, and on the OTGW32 without PSRAM every 30.0 to 30.1 s. #10 (A guard that is off never starts without a valid room temperature): test_sat_frost_guard.py, tests test_no_room_temperature, test_a_fault_counts_only_while_sat_controls and test_boot_grace_and_monitor_mode_wait.

Most of this code is the work of lane-1x, put on the present dev by otgw-dev-2.

Bench, build ledger of beta.1014+f07e579, one run per unit. On the Original OTGW with an S3 module (with PSRAM) on the real PIC: on at 5.0 C with CS=30 and CH=1 confirmed, still on at 6.5 C, off at 7.0 C with CS=0; a CS=0 from outside was replaced within 1 s. On the OTGW32 without PSRAM: nothing sent in the first 60 s after a restart, on 64.8 s after the restart command, CS=30 back 4.5 s after a CS=0, off at 7.0 C. Without a room temperature the SAT page says that there is no frost protection and why; Home says nothing about it, as designed. Not tested on a unit: a thermostat that asks for heat, and a real boiler.

Known limit, found by otgw-architect in the second reading: after the frost guard ends, a user CS= below 8 comes back, but the CH=1 of the guard stays. ADR-379 says nothing about CH after the guard.

Repaired tests: their stand-ins did not know the new functions, or counted commands that moved to one helper. No expected behaviour was changed except where the ADR changes it.

Screenshots on beta.1013, sample data, English at 1280 px and Greek at 375 px, dark theme: OTGW-field-data/_evidence/task-3780/shots2/. otgw-ux-designer, 2026-12-26 23:15: approved for RC4, nothing blocks. Point 6 of the page design (five languages, dark and light) is not proven by these pictures. There is also no picture of the row in the Technical view, nor of Home with the room temperature missing.

After RC4, looks only (otgw-ux-designer): about 8 px of space above #satFrost when it is a banner; only the first sentence bold on the SAT page, as on Home.

2026-12-27, landed on origin/dev in cb46d74c6 (RC4, beta.1017). The bench ran on beta.1014+f07e579. The firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9). Full test round: OTGW-field-data/_evidence/rc4-full/result.txt and _evidence/rc4-1017/PROOF_RC4.md; five test files were stopped by Windows Defender and count as not run there (rc4-full/DEFENDER_BLOCKED.md).

Correction, 2026-12-31 01:03, Claude-dev-2: the note above that ADR-379 says nothing about CH after the guard is wrong. ADR-379 names it under Consequences, Negative: "The guard does not put a user's CH=0 back when it stops. That is so today as well." Robert accepted that text on 2026-12-23. So it is a known and accepted drawback, not an open point; another behaviour needs an ADR that amends ADR-379.

2026-12-31 00:04 correction (Claude-dev-2): the CH=1 after the frost guard ends is an accepted known drawback of ADR-379 (Consequences/Negative: 'The guard does not put a user's CH=0 back when it stops. That is so today as well.'), Robert accepted 2026-12-23; no open point and no follow-up task (TASK-3989 closed obsolete). Changing it would be a change of ADR-379.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Frost protection now also works with a thermostat connected that asks for no heat, and the web page says when it is on and why it cannot work. In v2.0.2, first public in 2.0.0-beta.1017.

#1, #2, #3: tests/test_sat_frost_thermostat_3772.py, 16 of 16 red on the old code and green now; tests/test_ot_frost_hook_3772.py, 4 of 7 red on the old code and green now. Host tests only: no bench unit has a thermostat.
#4, #5: tests/webui frost-protection-3772, 17 of 17 red on the old page and green now, with before and after screenshots; both texts were also seen on the bench.
#6: PASS on the Original OTGW with an S3 module and on the OTGW32, ledger of beta.1014+f07e579, lines of 2026-12-26 23:46 and 2026-12-27 01:18.
#7: ADR-379 Accepted by Robert, register entry 699, notice posted before the build.
#8, #10: tests/test_sat_frost_guard.py, 41 tests green (host tests only); the exception of #8 is TASK-3771 #9.
#9: host test, and on the OTGW32 every 30.0 to 30.1 s.

Not shown on a unit: a thermostat that asks for heat, and a real boiler. Accepted in ADR-379 (Consequences, Negative): the guard does not put a user's CH=0 back when it stops, so after the guard a user CS= below 8 comes back but CH=1 stays. No follow-up task.
<!-- SECTION:FINAL_SUMMARY:END -->
