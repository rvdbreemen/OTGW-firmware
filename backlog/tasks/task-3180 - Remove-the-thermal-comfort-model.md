---
id: TASK-3180
title: Remove the thermal comfort model
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-02T05:39:00Z'
updated_date: '2026-12-04T21:57:00Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
ordinal: 1211000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D entries 515, 597 (Q-3048c A) and 598 (Q-3048d A): remove the Thermal comfort option completely; SAT controls on the measured room temperature in every path and humidity changes no control value; the summer cutoff (entries 190, 597) stays. Release 2.0.0: register entry 600 (Robert, "I want these changes in the 2.0.0 firmware", 1578524314670604460, 21:32:04 UTC, and "A", DM 1578525017971630142, 21:34:51 UTC): the four answers of entries 595 to 598 go into 2.0.0. Replaces TASK-3048 (rejected, entry 515).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Setting removed: bThermalComfort (SATtypes.h:626), its write and read (settingStuff.ino:473, :1382; a stored SATthermalcomfort is ignored on load, entry 597), REST (restAPI.ino:2343, :4511, :4667), MQTT command (MQTTstuff.ino:757), status JSON (SATcontrol.ino:5171), debug line (handleDebug.ino:113), settingsHelp.h:106, web UI (data/v2.js:1359, :4633, :4748)
- [ ] #2 Control path removed: SATcontrol.ino:2753-2770 (the Summer Simmer index as room temperature). Host test on the real satGetRoomTemp(): stored SATthermalcomfort true, fresh humidity 70 at room 22.0; old code returns 26.9, the fix returns 22.0. Red on origin/dev, green on the fix
- [ ] #3 Published topics go (entry 597): sat/summer_simmer_index and sat/summer_simmer_perception (SATcontrol.ino:5798-5802, retain false) and sat/thermal_comfort (:5956, retained). RETIRED-SAT-ENTITY lines in MQTTHaDiscovery.cpp kRetiredSatEntities for the three state topics (no discovery config exists for them); satCalcSimmerIndex and satSimmerPerception removed if nothing else calls them
- [ ] #4 Summer cutoff unchanged (entries 190, 597): bSummerSimmer, satUpdateSummerSimmer (SATcontrol.ino:8101-), the gates at :1748, :1901, :2596, :8731 and sat/summer_simmer_enable stay; a source test asserts they are present
- [ ] #5 Existing tests that assert the option are rewritten, not deleted silently: test_sat_comfort_adjust_removed.py:60-71, test_sat_mqtt_contract_1485.py:254, test_sat_humidity_source.py, the settings struct in test_sat_ble_pin_only.py:222; python scripts/run_tests.py green; evaluate.py --quick no new FAIL
- [ ] #6 ADR: a Proposed ADR for the removal of a setting, REST keys and MQTT topics (API contract change; adr-kit context 2026-12-04 found no ADR that governs Thermal comfort); docs: firmware-sat-spec.md (:1340, :2994-3010, :3324, :3413, :3428, :3834), manual en/nl, MQTT.md, REST docs
- [ ] #7 Bench (otgw-bench-tester): a unit with SATthermalcomfort true in settings.ini before the flash; after: no error, the setting gone from /api/v2/settings, the retained sat/thermal_comfort emptied, a humidity push changes no SAT room temperature or setpoint
- [ ] #8 Humidity input removed (coordinator decision 2026-12-04 23:03): the sat/humidity MQTT/REST command (satHandleHumidity, SATcontrol.ino:3468; MQTTstuff.ino:658, :726), the feed from the BLE sensor into state.sat.fHumidity (satNoteBleHumidity :3485), SAThumiditytimeout (SATtypes.h:627, settingStuff.ino:474, :1383, MQTTstuff.ino:758, SATcontrol.ino:5957) and the sat/humidity and sat/humidity_valid topics (:5738-5739); RETIRED-SAT-ENTITY lines for the retained sat/humidity_timeout_s and sat/thermal_comfort; sat/ble_humidity (the BLE sensor's own reading, SATble.ino:913) stays; a release-notes line names the removed setting and topics
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 22:5x otgw-architect: rescoped to 2.0.0 for entries 597 and 598 (register c3d964c). Old ACs 1-3 (written before Q-3048c/d were answered) replaced by ACs 1-8. Code read at origin/dev fdeda84ac: the only control use of humidity is SATcontrol.ino:2761-2770, reached through satGetRoomTemp (also by satRoomForHistory :2782); satTryRoomSource (BLE, areas, external, :2674-2708) and satFrostRoomTemp (:2855) use no humidity; sat/weather/humidity feeds no control value (SATweather.ino stores and prints it only). So entry 598 holds once the :2761 block is gone. Assignee @otgw-docs left as is; the coordinator assigns.

2026-12-04 23:0x otgw-architect: scope confirmed by register entry 600 at 80e9571 (opened): Robert, "I want these changes in the 2.0.0 firmware" (1578524314670604460) and "A" (DM 1578525017971630142). Coordinator 23:03: TASK-3180 does not wait for Sergeant D (he decided A); humidity input removed (now AC8), sat/ble_humidity stays; the removal ADR is Proposed, never self-accepted; assignee @otgw-dev.
<!-- SECTION:NOTES:END -->
