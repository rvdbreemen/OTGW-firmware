---
id: TASK-4048
title: >-
  SAT: name the room temperature source in the SATTICK line, and apply the
  sensor_noise scenario to the simulated room
status: To Do
assignee: []
created_date: '2027-01-01T23:56:20Z'
labels:
  - sat
  - firmware
  - remote-telemetry
  - simulation
  - diagnostics
dependencies: []
priority: medium
type: enhancement
ordinal: 3915000
workflow_history:
  - at: '2027-01-01T23:56:21Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Two gaps found while answering Robert's question of 2027-01-01 about measurement accuracy for SAT. (1) The SATTICK line (SATcontrol.ino:10214) carries osrc and rsrc for the outside and return source, but not the room source (_sat_roomSrc, SATcontrol.ino:3041-3057), so field noise cannot be attributed to BLE, areas, external or thermostat. (2) The sensor_noise simulation scenario adds noise to flow and return only (satGetFlowTemp/satGetReturnTemp, SATcontrol.ino:3723, :3730); the simulation branch of satGetRoomTemp() returns fSimRoomTemp without it, while SATtypes.h:422 says 'flow/return/room'. The room is the input SAT is most sensitive to (Kp = 2.0 x curve / 3, SATpid.ino:267), so a filter change cannot be tested against noise today. No change to how SAT controls a real boiler: a log field and a simulation input only. The recorder and the dashboard decoder match the SATTICK format (SATcontrol.ino:2812), so the new field needs the decoder side checked. Run 'python scripts/graph.py affected satGetRoomTemp' before the change and name the callers in the plan.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The SATTICK line carries the room source letter of _sat_roomSrc (S, B, A, E, T, F, N) as a new field; the hot-water tick is unchanged or carries it too, stated in the notes
- [ ] #2 docs/sat/sat-log-format.md describes the field, and the dl-remote-telemetry decoder and the dashboard decoder read a tick with and without it (test with both line forms)
- [ ] #3 With simulation on and the sensor_noise scenario active, the room temperature SAT reads carries noise of the set amplitude; with the scenario off or expired the room reading is bit-identical to before (host test, red on the old code)
- [ ] #4 A REST or MQTT read of the room temperature does not advance the noise sequence (same rule as SATcontrol.ino:5521-5522)
- [ ] #5 No behaviour change outside simulation: a host test or replay shows identical CS, MM and CH output for a recorded run before and after
- [ ] #6 Prerelease bumped with bin/bump-prerelease.sh, build through build.sh green, python evaluate.py --quick shows no new FAIL
- [ ] #7 Bench: the bench-tester confirms the new field in a live SATTICK line and in a decoded telemetry bundle
<!-- AC:END -->
