---
id: TASK-3855
title: >-
  Web UI: the browser keeps the graph history, also after a restart of the
  browser or the gateway (IndexedDB)
status: In Progress
assignee:
  - '@otgw-webui'
created_date: '2026-12-25T10:32:23Z'
updated_date: '2026-12-26T00:22:48Z'
field_updated_at:
  content: '2026-12-26T00:22:48.592Z'
  status: '2026-12-26T00:22:48.592Z'
  assignee: '2026-12-26T00:22:48.592Z'
labels:
  - webui
milestone: 2.0.0
dependencies:
  - TASK-3854
references:
  - TASK-3108
priority: high
ordinal: 3811000
workflow_history:
  - at: '2026-12-25T10:32:26Z'
    status: To Do
  - at: '2026-12-25T11:30:14Z'
    checked: {ac: [13]}
  - at: '2026-12-26T00:22:48Z'
    from: To Do
    status: In Progress
    checked: {ac: [15]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The web page keeps the measurements of the graph in the browser, in IndexedDB, a database that every browser has. After a reload of the page, a restart of the browser or an update of the gateway the earlier graph is there again, in the same browser and on the same address.

Words of Robert, 2026-12-25, coordinator session:
- 11:21, typed: "Sowieso, doe eens een onderzoek hoe je de data op kan slaan in de browser. Zodat je het makkelijk kan hergebruiken op het moment dat de applicatie opnieuw opgestart wordt. Er zijn toch mogelijkheden voor bij een browser. Een soort permanente opslag is dat. Zolang je in dezelfde browser opstart."
- About 11:30, interactive, when: "In 2.0.0 vóór RC3". How long: "24 uur fijn + 7 dagen (Recommended)", that is 24 hours at one point per 5 seconds and 7 days at the resolution of the gateway.
- About 11:30, typed: "Ook Dallas sensors en andere sensors uitlezen als die er zijn natuurlijk."

What it adds to the history in the gateway, which stays the basis (ADR-193, ADR-245): points per 5 seconds instead of 2 minutes, values that the gateway does not keep (hot water temperature, Dallas sensors), more than 1 hour on a board without PSRAM, and data from before a restart or an update.

What it does not do: it measures nothing while the page is closed or stopped by the browser. The store belongs to one browser and one address: the IP address and the .local name have separate stores. The browser may delete it, for example in a private window, when the disk is full, or in Safari after 7 days of use without a visit.

Design: a small module of our own in v2.js, no library. Compared: idb 8.0.4, idb-keyval 6.3.0, localForage 1.10.0 and Dexie 4.4.7; none of them merges, limits the age or knows the gateway. Fallback: idb. The full study is in OTGW-field-data/_comms/onderzoek_browseropslag_2026-12-25.md. Nothing of it was tried in a browser yet.

Order: after TASK-3854, before RC3. Related: TASK-3108 asks to keep the graph over an update in the gateway itself. This task shows it only in the one browser, so TASK-3108 stays open for the decision of Robert.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On an http address in the home network the earlier graph is there after a reload of the page and after a restart of the browser
- [ ] #2 The data of two gateways do not mix, also when a second gateway gets the address of the first
- [ ] #3 Two open tabs do not erase each other's values
- [ ] #4 A live point with empty fields does not hide values of the gateway
- [ ] #5 Loading the history twice does not give more rows of the gateway for the same period
- [ ] #6 With a blocked or full store the page goes on working, without an error window
- [ ] #7 Single values that were restored show their age and never look current
- [ ] #8 A button "clear the history in this browser" clears it, also for a second open tab, and says that the history in the gateway stays
- [ ] #9 Values of the simulation are never stored
- [ ] #10 Every sensor that is present is stored and shown again: Dallas, Bluetooth, S0 and others
- [ ] #11 Points of 5 seconds are kept for 24 hours and points at the resolution of the gateway for 7 days; older ones are removed; the size of one day is measured and is in the notes
- [ ] #12 No settings, passwords or keys are stored; the notes list every field that is
- [x] #13 An ADR for the store in the browser is accepted before the code goes to dev
- [ ] #14 Tested on desktop Chrome, on Firefox and on Safari on iOS; the notes name the versions and what was not tested
- [x] #15 While a simulation runs (the replay of a recording or the simulated boiler of SAT), the gateway stores an empty step in its own graph history; a test is red on the old code and green on the new code
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 11:32, coordinator: implementer otgw-webui, after TASK-3854. ADR check (otgw-docs, by searching all ADRs for IndexedDB and localStorage): no ADR covers this. The ones that name localStorage are about a preference or an update cache. A permanent store of measurements, with a retention time, a key per gateway and a rule for merging, is a new choice of architecture, so an ADR is needed that also says how it relates to ADR-193 and ADR-245.

Robert, interactive in the coordinator session, 2026-12-25 (asked 11:46, answered by 12:26): ADR-405 "Accepteren (Recommended)", with in the question that the address of a Bluetooth sensor is kept in the browser and that the 7-day button also shows without PSRAM. On the simulation: "Ja, leeg opslaan (Recommended)": the firmware stores empty steps while a simulation runs.

2026-12-25 12:28, coordinator: the empty steps in the firmware are for otgw-dev-2, build number 906; the page stays with otgw-webui. Criterion 13 stays open until the accepted ADR-405 is on dev (now on lane/adr-405).

Correction, 2026-12-25 12:30: ADR-405 is Accepted and on dev since eef21d0cf (12:27).

Criterion 13: ADR-405 is Accepted on dev in eef21d0cf; the source on dev has no IndexedDB code yet.

2026-12-26 otgw-docs, evidence opened and read. #15, on dev in a6cba0cd9 (beta.906): tests/test_graph_outside_source.py runs an interval with a replay and one with the simulated boiler of SAT. Old code 2 of 8 tests red, new code green. Run again on dev ecde73f20: green (OTGW-field-data/_evidence/docs-landing-ecde73f20/). Evidence: OTGW-field-data/_evidence/task-3856-3855/.

Firmware part: a step of the graph history in which a simulation ran, even for one second, is stored empty. After a replay the values of the recording stay in memory until the real bus replaces them; those are not stored either. The flame, hot water and heating flags count again when the boiler itself has answered MsgID 0. Known limit, found by reading: without a real boiler after a replay those three flags stay empty until a restart. #9 also needs the page part (otgw-webui, beta.903).
<!-- SECTION:NOTES:END -->
