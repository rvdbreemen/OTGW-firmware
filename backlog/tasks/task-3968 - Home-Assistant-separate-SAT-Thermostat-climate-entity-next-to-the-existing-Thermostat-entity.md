---
id: TASK-3968
title: >-
  Home Assistant: separate 'SAT Thermostat' climate entity next to the existing
  Thermostat entity
status: To Do
assignee: []
created_date: '2026-12-30 15:07'
updated_date: '2026-12-30T15:17:00Z'
labels:
  - ha
  - mqtt
  - sat
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert chose B (16:06, his words: 'Dan doen we B, een aparte SAT Thermostaat kaart. En dan staat de standaard Thermostaat kaart OFF.'): a separate Home Assistant climate entity 'SAT Thermostat' next to the existing Thermostat entity; the existing Thermostat card stays Off without a thermostat (ADR-156, TASK-3951=B). Design: own uniq_id (e.g. <node>-<src>-sat_thermostat), device block SAT/OTGW; curr_temp_t = sat/climate_current, temp_stat_t and temp_cmd_t = sat/climate_target (existing routing), min 5 / max 30 / step 0.5 / precision 0.1; modes off/heat with mode_stat_t = sat/enabled (ON->heat, OFF->off) and mode_cmd_t = sat/enabled (payload mapping); action_topic = new sat/hvac_action (heating when SAT is active and the boiler fires/CH on; idle when SAT is active but no heat demand; off when SAT is off or tripped). New topic + discovery in MQTTHaDiscovery.cpp/SATcontrol.ino. ADR-248 currently says 'there is no separate SAT climate entity': amend or supersede (architect, proposal + Robert). Docs MQTT.md (SAT Discovery Entities + climate), tests discovery JSON/MQTT topic list, build + bench. Owner Claude-dev (firmware) with architect/docs. 2.1.0 unless Robert wants it earlier in 2.0.2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A separate Home Assistant climate entity 'SAT Thermostat' is discovered with its own uniq_id and SAT/OTGW device block, with the temperatures, modes and action as designed.
- [ ] #2 The existing Thermostat entity stays Off without a thermostat (ADR-156 unchanged).
- [ ] #3 ADR-248 is amended or superseded; MQTT.md, discovery JSON and MQTT topic list tests are updated; build and bench done.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 16:13 Robert answered interactively 'ja' on ADR-435 point 1: the new SAT Thermostat card may switch SAT on and off (Home Assistant shows those buttons; the price: 'turn all thermostats off' also turns SAT off; 'heat' lifts a safety stop). ADR-435 stays Proposed until points 2 and 3 and the reference rule in ADR-248 are answered.

2026-12-30 16:14 Robert answered interactively 'ja' on ADR-435 point 2: everyone gets the SAT Thermostat card, also when SAT is off (like the other SAT entities; status off). Question 3 follows: does the existing card keep setting the SAT target while SAT is on (ADR-248)?

2026-12-30 16:15 Robert answered interactively 'ja' on ADR-435 point 3: the existing Thermostat card keeps setting the SAT target while SAT is on (ADR-248 still works in that; Off without a thermostat as chosen earlier); the new SAT Thermostat card comes next to it (everyone gets it; may switch SAT on/off; reads sat/room_temp).

2026-12-30 16:16 Robert accepted ADR-435 interactively ('ADR-435 accepted') after the three yes answers; the architect adds them and sat/room_temp and sends the final sha; Robert sends his own DM line 'ADR-435 <sha> Accepted' for the adr accept.
<!-- SECTION:NOTES:END -->
