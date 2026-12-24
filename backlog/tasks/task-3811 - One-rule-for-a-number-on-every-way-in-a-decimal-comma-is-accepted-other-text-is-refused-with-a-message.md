---
id: TASK-3811
title: >-
  One rule for a number on every way in: a decimal comma is accepted, other text
  is refused with a message
status: To Do
assignee: []
created_date: '2026-12-24T08:18:35Z'
labels:
  - sat
  - mqtt
  - rest-api
milestone: 2.1.0
dependencies:
  - TASK-3808
priority: low
ordinal: 3767000
workflow_history:
  - at: '2026-12-24T08:18:37Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The settings accept "0,69" and refuse text since TASK-3733 and TASK-3782. The other places that take a number each have their own rule. Read in the code, at 55ce1c423 with the changes of TASK-3782:
1. MQTT set/<id>/otgw32/room_temp and room_setpoint (MQTTstuff.ino:1034) convert with atof(). "20,5" becomes 20. A text such as "unavailable", which Home Assistant can send when a sensor drops out, or an empty message becomes 0. The only check behind it is -40 to 127 (OTDirect.ino:3330 and 3337), so 0 passes and is queued for the boiler as room temperature (MsgID 24) or room setpoint (MsgID 16). OT-Direct only. Refusing text there is TASK-3808; accepting the decimal comma stays here.
2. The SAT values target, room, outdoor, area and zone temperature, zone setpoint, PV surplus and sun elevation refuse a comma and other text and keep the old value (SATcontrol.ino, satHandle...). REST answers 400. Over MQTT nothing says why: the debug log shows the command, but not that it was refused.
3. The SAT simulation event over REST ("event", "value", "duration_s") converts with atof() and atoi(): "0,5" and "abc" both become 0. A bench function.
4. POST /api/v2/sat/markers converts "outside_temp" and "flow_temp" with atof(): "5,5" becomes 5 and "abc" becomes 0. A range check follows (outside -15 to 25, flow 10 to 90).

Proposal: one shared function that reads a whole text as one number, with a point or a comma, and says when it is not a number. Every place above uses it.

Evidence: found by lane-1x (points 3 and 4) and BlueFlame (points 1 and 2), lines checked by lane-1x. Code read, nothing was run. No user has reported it. Not checked: what the web page sends to the markers route.

Robert, interactive in the coordinator session, answer received about 08:57 on 2026-12-24: "Logregel weinig geheugen, Bouwlogboek controleert, Eén regel voor getallen" (all three small tasks chosen).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every place in the description takes "20,5" and "20.5" as the same value.
- [ ] #2 A text that is not one number, an empty text included, changes nothing and sends nothing to the boiler. REST answers 400; over MQTT the debug log has one line that names the command.
- [ ] #3 Numbers that are accepted today stay accepted.
- [ ] #4 A test on the real code is red on the old code and green on the fix, for every place.
- [ ] #5 docs/api/README.md, docs/api/openapi.yaml and docs/api/MQTT.md describe the rule.
<!-- AC:END -->
