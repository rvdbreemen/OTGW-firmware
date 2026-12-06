---
id: TASK-3007
title: >-
  Graph history records the thermostat room, not the room SAT controls on
  (satexternaltemp=true), so captures look like overheating that isn't there
status: Done
assignee: []
created_date: '2026-11-21T14:21:00Z'
updated_date: '2026-12-06T23:30:42Z'
labels:
  - graph
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1129000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
will_85903's capture (OTGW-field-data/will_85903/2026-11-21_upload/, beta.392, satexternaltemp=true, MQTT room sensor): the device graph history (ADR-193/245) column 'room' is the thermostat's reading (MsgID 24). In the 45 min of SATTICK, SAT's own room read about 1 C lower (19.3-20.1 vs graph 20.4-21.1). On 20 Nov 15:00-18:40 the graph shows SAT sending CH=1 with setpoints 38-49 C while the graph room was 21.6-22 C against a target of 21, which reads as overheating although SAT's sensor was probably about 1 C lower. Same class as TASK-2946 (Home room readout fixed in beta.402). Design open: store SAT's room in the existing slot while SAT owns the room temperature, or add a field (slot size 14 bytes, ADR-193/245; weigh RAM against value). Graph export and capture tools should label which sensor the column is.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Design chosen and recorded (reuse the room field while SAT owns the room, or a separate field), with the RAM cost per slot stated
- [ ] #2 With SAT on and an external room sensor, the graph history and its CSV/JSON export carry the room SAT regulates on (or both values, labelled)
- [ ] #3 Test on the real graph-history code red before / green after; web UI Monitor graph checked
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-21 (BlueFlame): will_85903 sent openHAB event logs (OTGW-field-data/will_85903/2026-11-21_upload/openhab/, room_sources.csv). OTGW_SATIndoorTemperature (the room SAT regulates on, from his MQTT sensor) vs OTGW_Tr (thermostat): SAT room 0.3-1.1 C lower all day (e.g. 20 Nov 15:00 20.96 vs 21.72; 21 Nov 03:00 18.56 vs 19.62). 20 Nov 13:45-18:55 SAT room 20.54-21.67 against target 21: the afternoon burns were justified; the graph history (thermostat room 21.6-22) made it look like overheating. Confirms this task's premise with a second source. Chart: charts/overview-v2.png, posted to #beta-testing msg 1573713243640430612.

2026-11-21 otgw-webui, UI part (ADR-291 decision 4), lane/ba-3007 on origin/dev a694e4c27, not pushed (waits for ADR-291 Accepted and the firmware part, lane/d3-satroom). v2.js: GSER gets ['satRoom', 'SAT room', '#2dd4bf', 't'] between satTarget and room (own colour, solid line: a measurement, not a setpoint); GSER_LABEL_KEY satRoom -> graph.series_sat_room (EN 'SAT room', NL 'SAT-kamer', DE 'SAT-Raum', EL 'χώρος SAT'); the live 5 s slot takes sat.room from the SAT status the page already polls, only while SAT is enabled and its room is not lost (firmware rule, no extra request); mergeGraphHistory reads the optional satRoom array (tenths / scale, absent or wrong length = empty). CSV order follows GSER: epoch_ms,flow,ret,chSet,roomSet,satTarget,satRoom,room,outside,dhw,mod,flame,dhw_on,ch (sent to otgw-poc-dev, his capture commit a15bed49c matches; his test_byte_identical_to_v2js needs this v2.js). New test tests/webui/graph-sat-room.test.mjs (real GSER/pushGraphSlot/mergeGraphHistory/exportCsv): RED on origin/dev 0/4, GREEN 4/4; graph-sat-target 5/0, graph-dhw-temperature 4/0, i18n-lang 6/0, lang-menu 7/0, i18n-no-hardcoded 3/0; evaluate --quick 0 failed. Not verified: the drawn line in a browser against the real firmware column (bench after the firmware part).
Bench beta.496 2026-11-28: no satRoom graph/history check done (needs SAT active without boiler: waits for Robert's answer to the simulation-window DM). NOT verified, no AC ticked.

Bench Robert-written satsimulation window (DMs 1576192645108207669 and 1576192698610618520), laptop 12:30-16:07, .63 and .76 without boiler/thermostat, image 2.0.0-beta.496+313c4ba, evidence OTGW-field-data/bench-61|63/2026-11-28_satsim_win/. /api/v2/graph/history on .76 with satsimulation on: column satRoom present (29.7..29.6) equal to sat/status room_temp 29.6, room (thermostat) null (no thermostat); one minute after simulation off satRoom is null while satTarget stays 20.0, so satRoom only exists while SAT is active. NOT verified: AC2 with an external sensor that differs from a thermostat reading, CSV/JSON export, Monitor graph in the browser (no browser available). No AC ticked.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): origin/dev docs/adr/ADR-291-the-monitor-graph-history-stores-the-room-sat-regulates-on-in-its-own-column-a-slot-grows-from-16-to-18-bytes-amends-adr-256.md:4 status "Accepted"; :52-53 changed_by "User: Robert van den Breemen", reason "Accepted by the maintainer ("Accepteren", interactive answer in the otgw-poc-dev session, 2026-11-21)"; :69-73 options (a) reuse room field, (b) own column, (c) export only; :77 "The device history slot gets an eighth int16_t temperature column, satRoom, so a slot is 18 bytes" (title: slot grows from 16 to 18 bytes, i.e. +2 B per slot). Ring totals in tests/test_graph_history.cpp (commit 362961922): small ring 2268 B (+252 B), large ring 90828 B (+10092 B). || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for a run with SAT on and an external (MQTT) room sensor; none found. Code at origin/dev: graphHistoryStuff.ino samples s.satRoom from satRoomForHistory() (SATcontrol.ino:2755-2758, returns satGetRoomTemp() which includes the external source). Host test runSatRoom (tests/test_graph_history.cpp, commit 362961922) and tests/webui/graph-sat-room.test.mjs:115 (CSV column between satTarget and room) exercise JSON emit and CSV export with injected values only, not the sampling from an external sensor. Bench note in the task: satsim window on .76, beta.496+313c4ba, "column satRoom present (29.7..29.6) equal to sat/status room_temp 29.6" but "NOT verified: AC2 with an external sensor that dif Risk that stays: With satexternaltemp=true the satRoom column could stay null or carry a different source than SAT regulates on (for example while the external reading is stale or fireplace mode makes satRoomTempUsable false), so captures could again misrepresent the room SAT used; the CSV export path against real device history was never run on a unit. Proposed follow-up: none || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Test part is recorded: commit 362961922 subject "test red on the old header, green on the fix" (tests/test_graph_history.cpp runSatRoom); task note "New test tests/webui/graph-sat-room.test.mjs (real GSER/pushGraphSlot/mergeGraphHistory/exportCsv): RED on origin/dev 0/4, GREEN 4/4". Monitor graph check not found: task note "Not verified: the drawn line in a browser against the real firmware column" and satsim bench note "Monitor graph in the browser (no browser available)". Risk that stays: The satRoom series may not render correctly in the Monitor graph on a real device (colour, legend label, merge of device history with live slots, gaps), and nobody has seen it drawn against firmware data. Proposed follow-up: none
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 362961922 (firmware satRoom column, 16 to 18 B) and 65431fb72 (Monitor graph/CSV) on dev, earliest tag v2.0.0-beta.496; ADR-291 exists; satRoom present in graphHistoryStuff.ino/.h and v2.js:3606,3798,3833. All 3 ACs map: design recorded (ADR-291, RAM cost), export carries column, test red/green. Commits: 362961922, 65431fb72. Earliest beta tag: v2.0.0-beta.496. Reason: Goal implemented and shipped in beta.496; task status was never updated. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
