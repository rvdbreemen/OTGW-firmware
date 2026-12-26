---
id: TASK-3772
title: >-
  Frost guard: also with a thermostat connected, with a clear message on the web
  page
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-23T17:44:14Z'
updated_date: '2026-12-26T09:17:58Z'
field_updated_at:
  status: '2026-12-24T18:36:48.202Z'
  assignee: '2026-12-26T09:17:58.479Z'
  content: '2026-12-26T09:16:57.406Z'
labels:
  - sat
  - firmware
  - webui
milestone: 2.0.0
dependencies: []
priority: high
type: feature
ordinal: 3731000
workflow_history:
  - at: '2026-12-23T17:44:57Z'
    status: To Do
  - at: '2026-12-24T18:36:48Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T13:29:20Z'
    checked: {ac: [7]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23. 18:35: no room temperature from any source means no frost guard. 18:37: "De thermostaat als die aangesloten is telt wel degelijk mee." 18:41: "1. vorstbeveiliging, ja als de temperatuur lager dan 6C wordt, dan schakelt de vortbeveigliging in." (answer to: may the guard act while the thermostat is connected and asks for no heat). 18:42: "3. ja, 2.0.0 je moet er taken van mkaen ... voor de vorstbeveiliging met duidelijke melding op de webpagina dat de vorstbeveiliging ingeschakeld is." Today the guard acts only without a thermostat and reads only BLE and the external source (SATcontrol.ino:3007-3151, ADR-294, TASK-3021). The design is ADR-379 (Proposed, amends ADR-294); it changes register entries 460, 461 and 485. Code starts after Robert accepts ADR-379 and Sergeant D has had the notice.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With SAT off and a thermostat connected that asks for no heat, the guard sends CS=30 with CH=1 at a room of 6.0 C or lower and stops at 7.0 C; a test is red on the old code and green on the fix
- [ ] #2 When the thermostat asks for heat, the guard lets go at once and the thermostat values reach the boiler
- [ ] #3 The room temperature of the thermostat (MsgID 24, at most 5 minutes old) counts as a source next to BLE, MQTT and REST
- [ ] #4 While the guard is active, the web page says clearly that frost protection is switched on, with the room temperature; before and after screenshots
- [ ] #5 Without a valid room temperature the web page says that there is no frost protection and why
- [ ] #6 Bench test on an OTGW32 and on a Classic with an S3 module, on the test broker
- [x] #7 ADR-379 is accepted by Robert, the register entry exists and Sergeant D has had the notice before the build
- [ ] #8 When the guard is on and every room temperature becomes too old, it keeps heating for at most 6 hours after the last valid reading and the page warns; a new reading of 7 C or higher, or the thermostat asking for heat, ends it; a guard that is off never starts without a valid reading. Exception: when the user switches off the room sensor the guard uses, the guard stops at once (TASK-3771 AC9).
- [ ] #9 The guard repeats CH=1 together with CS=30 about every 30 s, so a CH=0 from someone else does not leave the heating off while the guard is on; red on the old code, green on the fix
- [ ] #10 A guard that is off never starts without a valid room temperature; during a boiler fault stop and in monitor mode the guard does nothing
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
<!-- SECTION:NOTES:END -->
