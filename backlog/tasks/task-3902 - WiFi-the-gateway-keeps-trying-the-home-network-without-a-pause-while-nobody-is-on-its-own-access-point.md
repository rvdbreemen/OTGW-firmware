---
id: TASK-3902
title: >-
  WiFi: the gateway keeps trying the home network without a pause while nobody
  is on its own access point
status: To Do
assignee: []
created_date: '2026-12-26T19:23:09Z'
updated_date: '2026-12-29T23:26:30Z'
field_updated_at:
  content: '2026-12-29T23:26:30.470Z'
labels:
  - wifi
milestone: 2.1.0
dependencies:
  - TASK-3881
priority: medium
ordinal: 3858000
workflow_history:
  - at: '2026-12-26T19:23:24Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
After a longer WiFi outage the gateway runs its own access point and tries the home network for 30 seconds every 5 minutes. This task lets it try without a pause as long as no device is on its own access point, so that it is back sooner when the home network returns. It was criterion 6 of TASK-3881 and moved to 2.0.1, because it needs a trial with a phone first.

The ESP32 has one radio. While it looks for the home network it leaves the channel of its own access point again and again. In arduino-esp32 issue 2639 (2019) a phone could still join, but no traffic came through. If setting up through the access point stops working, a gateway can only be reached by cable or USB after a change of the router.

The trial needs no new build: RC3 (beta.999) already tries without a pause between about 1 and 6.5 minutes after the home network is gone, and rests between about 6.5 and 11.5 minutes (read in the code). The home network must really be gone; a block in the router is not enough.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Trial with a phone on RC3 or later, with the home network really gone: joining the gateway's own access point and opening its page around minute 3 (no pause) and around minute 8 (rest). For each: whether it works and how many seconds it takes, three times if possible. The result and the choice that follows from it are in the notes before the code
- [ ] #2 When no device is on the gateway's own access point, the gateway keeps trying the home network and does not disconnect at the end of a try. With a device on it, a try still ends after 30 seconds and the next one comes after 5 minutes. In both cases a join that is still waiting for its address gets 30 seconds more (criterion #1) and is broken off after that (criterion #2). Host test, red on the old code.
- [ ] #3 python evaluate.py --quick shows no new FAIL, and the other WiFi tests are green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-26, before 20:17, passed on by the coordinator: "Ik ben niet thuis. Dus sla over of test zonder mij.", to the question about the trial with a phone. Before that, about 08:06: "Ook blijven proberen (Aanbevolen)". So the wish stays and the trial comes first. When joining around minute 3 fails or takes clearly longer, the rule becomes tries with a pause in between, and criterion 2 needs a new text from Robert. Description of the trial by otgw-dev: OTGW-field-data/_comms/task-3881/phone-trial_2026-12-26.md (local).

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
