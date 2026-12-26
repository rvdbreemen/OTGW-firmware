---
id: TASK-3883
title: The location choice also sets the time zone
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-26T09:27:55Z'
updated_date: '2026-12-26T09:28:51Z'
field_updated_at:
  content: '2026-12-26T09:28:51.460Z'
labels:
  - webui
  - firmware
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3839000
workflow_history:
  - at: '2026-12-26T09:27:59Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-26, order passed on by the coordinator at 10:27: "Use location to setup time zone as well. By guess country and then the time zone. Use an online service if available for this."

When the user sets the location (the dialog and the step of the first setup), the page also proposes the time zone (setting ntptimezone). The two services that the page already asks give one: GeoJS has the field timezone, and so has every result of the Open-Meteo place search (read in the documentation of both on 2026-12-26). So the country does not have to be guessed and no new service is needed.

The gateway takes any text as time zone. A name that it does not know is replaced later, at the time synchronisation, by the default zone, without a message to the user (networkStuff.ino:2470-2474 at 4191976e9).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 When the place comes from GeoJS or from the place search, the page proposes the time zone that the service gives for that place, and after the yes of the user that zone is stored in ntptimezone. A test covers both services.
- [ ] #2 Before the save the page shows the present time zone and the proposed one. The user can accept the proposal, keep the present zone or change it. A test covers the three choices.
- [ ] #3 When the proposed zone is the present one, the page asks nothing and writes no time zone. A test covers this.
- [ ] #4 With typed coordinates or the location of the browser, the page proposes the time zone of the browser and says that the proposal comes from the browser and not from the chosen place. A test covers this.
- [ ] #5 When a service gives no answer or no time zone, the present time zone stays. A test covers this.
- [ ] #6 The gateway refuses to save a time zone that it does not know: the old zone stays and the page says so. A host test on the real code is red before the change and green after. The change uses no extra static RAM (numbers before and after in the notes).
- [ ] #7 When the time zone cannot be saved, the location stays saved and the page says what was not saved. A test covers this.
- [ ] #8 No new outside service and no call from the gateway (ADR-318, ADR-327). The privacy text is checked and updated where needed.
- [ ] #9 The page tests are red on the old code and green on the fix, and a real browser shows the proposal, with screenshots.
- [ ] #10 The texts exist in the five languages. python evaluate.py --quick shows no new FAIL, and the existing tests of the location dialog and the first setup are green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: milestone 2.0.0, before RC3. Robert, typed in the coordinator session after 10:27: "Tijdzone advies zichtbaar voor 2.0.0 voor RC3." (passed on by the coordinator, 10:30). Build number beta.978. Work starts after TASK-3796. The criteria join the list of the coordinator (10:27) and the list of otgw-webui (10:26).

Open before the code: ADR-318 says that the gateway stores "only the two existing coordinates and one opt-out flag" for the location. Writing ntptimezone from the same dialog goes past that text, so the architect says whether the ADR needs an addition.
<!-- SECTION:NOTES:END -->
