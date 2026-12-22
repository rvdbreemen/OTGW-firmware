---
id: TASK-3705
title: >-
  SAT values count as sent when MQTT refused them, and stay missing for 7 to 11
  minutes
status: To Do
assignee: []
created_date: '2026-12-22T09:17:44Z'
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
<!-- AC:END -->
