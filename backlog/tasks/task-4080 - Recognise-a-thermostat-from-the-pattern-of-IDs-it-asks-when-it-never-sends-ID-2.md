---
id: TASK-4080
title: >-
  Recognise a thermostat from the pattern of IDs it asks when it never sends ID
  2
status: To Do
assignee: []
created_date: '2027-01-02T19:20:25Z'
updated_date: '2027-01-02T19:20:51Z'
field_updated_at:
  content: '2027-01-02T19:20:51.994Z'
labels: []
milestone: 2.2.0
dependencies:
  - TASK-4071
priority: low
ordinal: 3925000
workflow_history:
  - at: '2027-01-02T19:20:49Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A thermostat that never sends ID 2 stays "Unknown, not seen" in the first version of the identity plan (TASK-4071). An estimate from the message IDs it asks could name a possible maker. Robert chose on 2 January 2027 not to build this now. Measured on the local recordings: with 14 thermostats whose maker is known from ID 2, the rule was right 3 times, wrong once and silent 10 times, so about 1 in 4 estimates is wrong. This task waits until more units send ID 2, so that the rule can be tested on more known thermostats.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The rule is tested again on all recorded thermostats with a known maker, with the numbers right, wrong and silent in the notes
- [ ] #2 Robert decides on those numbers whether the estimate is built, and whether it is on or off by default
- [ ] #3 When it is built: an estimate is marked as an estimate everywhere, can be turned off, and never replaces a name from ID 2 or 126
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, Discord DM 1588999759085965457, 2027-01-02 20:17: "A." His answer to the question whether a thermostat without ID 2 gets an estimate (DM 1588996864227807374): A is not to build it now, and to keep it as a separate task for later. Robert had first approved the estimate as on by default (DM 1588989828299624550); this answer replaces that.
<!-- SECTION:NOTES:END -->
