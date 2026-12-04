---
id: TASK-3254
title: >-
  sat/status and MQTT: outside_src (sensor / weather / none), read-only display
  field
status: In Progress
assignee:
  - '@claude'
created_date: 2026-12-04 14:09
updated_date: '2026-12-04T17:49:00Z'
labels:
  - sat
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The web UI must credit Open-Meteo on the SAT outside tile only when its value came from the weather fetch (ADR-318, TASK-3249). The firmware knows the source (_sat_outsideSrc: S simulation, E external push, O OT-bus MsgID 27, W weather, R restored, N none; SATcontrol.ino:2977, precedence sensor before weather) but emits only outside_temp. Add a read-only display field, same pattern as room_temp_source (TASK-3015). Coordinator decision 2026-12-04 15:07: option A, exact field, no guessing in the UI. No change to control behaviour. The web side (TASK-3249) ships together with this field, not before; an absent field means unknown, no credit. Mapping proposal: weather for W, sensor for O and E, none for N; the developer decides S and R and documents it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 outside_src value comes from _sat_outsideSrc (SATcontrol.ino:2977), values sensor / weather / none, S and R mapping documented
- [ ] #2 REST /api/v2/sat/status carries outside_src next to outside_temp
- [ ] #3 Flat per-value retained MQTT topic sat/outside_src, like sat/room_temp_source (ADR-101)
- [ ] #4 docs/api README.md (REST) and MQTT.md updated; say whether the static-echo block of TASK-3129 must list the new field
- [ ] #5 Host test red on old code, green on the fix; NO change to control behaviour
- [ ] #6 Bench: field shows weather on a unit without MsgID 27 and sensor on a unit with it (bench-tester)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 otgw-poc-dev, code done in wt-3254 (branch lane/task-3254 off origin/dev 9004d98ff), NOT committed yet (the banner bump waits for the push slot: 540-542 are taken by 3255 and the web bundle). Design: satOutsideSourceName() (SATcontrol.ino after satResolveOutsideTemp) maps the resolver letter: S simulation, E external push, O OpenTherm MsgID 27 -> sensor; W -> weather; R restored from flash and N -> none (the origin of a restored value is not kept, so nothing is credited to the weather service for it). REST: outside_src next to outside_temp in /api/v2/sat/status, taken right after the resolve in the snapshot (like roomSrc). MQTT: retained sat/outside_src in the run-time region of satPublishMQTT, so NOT in the TASK-3129 static echo (AC4 question answered: the echo block does not list it; tests/test_sat_static_echo_3129.py RUNTIME list now includes it, so a leak goes red). Limit: while SAT is held back or the source is lost the run-time topic keeps its last retained value, like sat/outside_temp; the live source is the REST field. Evidence: tests/test_sat_outside_src_3254.py 6 tests, red on the old code (5 failures + 1 error), green with the fix (6 OK); neighbours OK: static_echo_3129 4, sat_mqtt_state 32, sat_mqtt_contract_1485 15, sat_loop_integration 26, ha_climate_sat_follow 29; evaluate.py --quick 103 passed, 0 warnings, 0 failed. Docs: docs/api/MQTT.md, README.md, openapi.yaml. NOT verified: real broker, the REST snapshot at run time (source check only), bench (AC6: weather on a unit without MsgID 27, sensor with it). Patch saved: TEMP/task3254.patch.
<!-- SECTION:NOTES:END -->
