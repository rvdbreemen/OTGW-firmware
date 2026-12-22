---
id: TASK-3705
title: >-
  MQTT messages count as sent when MQTT refused them: SAT values, discovery
  configs, PIC settings and cleanups
status: To Do
assignee: []
created_date: '2026-12-22T09:17:44Z'
updated_date: '2026-12-22T09:36:40Z'
labels: []
milestone: 2.0.0
dependencies: []
references:
  - TASK-3703
priority: high
ordinal: 3681000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The SAT publish helpers in src/OTGW-firmware/SATmqttPublish.cpp update their shadow (last value, epoch, next deadline) before they call sendMQTTData(), and they ignore its result. When MQTT refuses the message, the helper treats the value as sent.

How long a refused value stays missing at the broker (read at 484b011a8). A retained topic keeps its old value meanwhile; any other topic shows nothing new.
- publishIfChangedF, publishIfChangedI, publishIfChangedB, publishIfChangedS, publishIfChangedBStr: until the value changes again compared with the REFUSED value, or until the periodic resend. That comes 7 to 11 minutes later (SATmqttPublish.h:57-58), or 0 to 11 minutes later after the first publish since boot. Home Assistant coming back online also resends all (g_satShadowEpoch).
- publishJsonAttrIfChanged: until one of its source values changes, or the same periodic resend. The change signal itself is lost.
- Each further refusal at the resend adds 7 to 11 minutes. BLE sensors expire in Home Assistant after 1260 s (ADR-303), so two refused resends in a row can show a working sensor as unavailable.

Public beta v2.0.0-beta.706 has the same fault. The helpers there also set the shadow first and drop the result (SATmqttPublish.cpp:115-120, 134-139), and its library refuses every publish while the largest free block is below 16384 B (Config.h:32, Packet.cpp:315).

Related to TASK-3703, which makes refusals rarer but does not cure this. The order "shadow before publish" was chosen so that a publish which yields cannot send twice (comment at SATmqttPublish.cpp:11-15): keep that property, for example by restoring the deadline after a refusal.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test with the real helpers: a refused publish is offered again on a later pass, for every helper including the JSON blob; red on the old code, green on the fix
- [ ] #2 Host test: an accepted publish is sent once, also when sendMQTTData() re-enters the helper
- [ ] #3 Host test: while MQTT keeps refusing, the retries have a minimum interval, so they cause no burst and no log flood
- [ ] #4 python evaluate.py --quick shows no new FAIL and fixed RAM stays within check_static_ram.py
- [ ] #5 Field signal of a named public beta that carries the fix, read back and quoted here
- [ ] #6 Host test with the real discovery code: a config that MQTT refused for memory is offered again and its id is not marked done; a config that does not apply is still passed; a config that never fits does not block the other ids. Red on the old code, green on the fix
- [ ] #7 Items 3 to 7 of the list in the notes are fixed here with a host test each, or have their own follow-up task that is named here
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Scope widened on 2026-12-22 on the coordinator's order (relayed by otgw-architect): this task covers every message that counts as sent or done although the publish was refused. The list is from otgw-architect; otgw-dev opened every cited line at 484b011a8, and each one holds.
1. SAT and BLE values: see the description.
2. Discovery configs: discNote() keeps the slot only when discoveryCanPublishNow() is false (MQTTstuff.ino:3323-3344), and that asks for less free memory than the publish itself. Otherwise the config is passed, cursor.acc is an OR (:3842), and the id is marked done when one of its configs went out (:3199-3202). Ids that need all their configs do retry.
3. Dallas configs: the pending bit is cleared whatever happened (:3172-3178).
4. Retired entities: clearRetiredSatEntityAt() returns true without looking at the publish (MQTTHaDiscovery.cpp:3980-3998).
5. PIC settings: the new value is stored before the publish and the result is ignored (OTGW-Core.ino:1554-1558).
6. Unsupported ids: publishBoilerUnsupportedMsgids() returns nothing (MQTTstuff.ino:2525) and both callers clear the dirty flag (:1985-1986, OTGW-firmware.ino:1119-1122).
7. Topology cleanup: the bit is cleared whatever was cleared, and the end is saved as finished (MQTTstuff.ino:4497-4518).

Order of work: 1 and 2 first; 3 to 7 may be a second step.

Design advice from otgw-architect, to weigh in the plan:
- Use the result of the publish itself, not a second look at free heap: the JSON buffer is freed by then, so the check can say yes again.
- Keep "refused" apart from "this entity does not apply". Only the first may retry.
- A retry needs a pause. The deferred SAT path with its 500 ms retry fits.
- One shared "is there room" check for the publish, the SAT pacer and the discovery retry is a design choice inside this task.
- One-time messages (event_report, command_dropped) may stay lost; no queue for them.
This changes when a SAT value is sent, not how SAT controls the boiler.
<!-- SECTION:NOTES:END -->
