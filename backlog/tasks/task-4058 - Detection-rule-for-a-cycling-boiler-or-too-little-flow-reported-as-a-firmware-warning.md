---
id: TASK-4058
title: >-
  Detection rule for a cycling boiler or too little flow, reported as a firmware
  warning
status: To Do
assignee:
  - '@claude-architect'
created_date: '2027-01-02 00:21'
updated_date: '2027-01-02T00:35:00Z'
labels:
  - telemetry
milestone: 2.2.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 00:22 (Robert DM 1588713212034027674: yes, contact the owner; 'Can we also record this kind of data in rules so we can report it as part of the firmware?'): firmware reports by itself that the boiler is cycling due to probably too little flow. Proposed rule (2 January 2027): count a burn as 'hot too soon' when the water was colder than requested at the start, the flame burned for at most 2 minutes, and the water got at least 10 C hotter than requested. Give the message when this happens 3 times or more per hour, in at least 4 hours of one day. Hot water burns do not count. Report only, the control does not change. Checked on 2 January 2027 on private field data (TASK-4053): 85 days of 20 units. The one unit with the fault is found on all 3 of its days, no other unit gets the message. A first version (2 hours, no start condition) gave one more message, partly wrong; the start condition and 4 hours were chosen after seeing this data and there is only one clear case, so new data must confirm them. Message text (English): 'The boiler gets too hot soon after it starts, again and again. Often too little water flows through it. Check that enough radiator valves are open, that the pump runs, and look for air or a dirty filter.' Visible in the web UI and as an MQTT topic with a Home Assistant sensor (new topic contract: check ADR). Owner @claude-architect; milestone 2.2.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A recording of the unit with the fault gives the message; recordings of three units with many short burns but normal water temperature, or with a single bad hour, do not.
- [ ] #2 Domestic hot water and SAT off give no message.
- [ ] #3 The regulation is the same with and without the message.
- [ ] #4 The message disappears after a day without the pattern.
- [ ] #5 The rule is checked on at least 7 days of new data, from after 2 January 2027.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 00:22 proposal _comms/task-4053-melding-pendelen-voorstel-20270102-PRIVATE.md (contains unit ids; keep the private details outside the public backlog). Limits are chosen on one day of data and must be validated on other days. The flow is not measured -> the message must not name a cause as a fact. The limits are a proposal: 2 min flame, +10 C, 3x per hour, 2 hours per day; message only, no regulation change. Research task: validate on other days.
<!-- SECTION:NOTES:END -->
