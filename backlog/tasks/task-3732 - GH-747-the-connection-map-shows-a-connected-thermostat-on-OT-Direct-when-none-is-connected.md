---
id: TASK-3732
title: >-
  GH-747: the connection map shows a connected thermostat on OT-Direct when none
  is connected
status: To Do
assignee: []
created_date: '2026-12-23T09:13:50Z'
labels:
  - github
  - rc2-blocker
milestone: 2.0.0
dependencies: []
ordinal: 3699000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub https://github.com/rvdbreemen/OTGW-firmware/issues/747. On OT-Direct the connection map takes the thermostat link from health.otgwconnected, so it is green without a thermostat.
ADR-155 (Accepted) chose that source, so the repair needs an amendment of ADR-155 or a superseding ADR, and its text goes to Robert first.
Care: a disconnected thermostat in master mode must not count as a connection issue; the boiler link is out of scope.
Facts, repair and red tests: OTGW-field-data/_comms/webui_reading_746_747_2026-12-23.md (code read on origin/dev 09389545a; nothing run, no reproduction).
Robert, typed 2026-12-23 10:05: "Ja, je mag #746 ben #747 na rc1 oppakken, maar voor rc2 afronden."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Robert has seen and approved the text of the ADR-155 amendment (or superseding ADR) before the code lands
- [ ] #2 A test on the real page code (data/v2.js) is red before the repair and green after: on OT-Direct with thermostatconnected false the thermostat is not ok in master mode (and not an issue) and is down in gateway mode; with true it is ok
- [ ] #3 Screenshot of the connection map before and after, with synthetic data
- [ ] #4 python evaluate.py --quick shows no new FAIL
- [ ] #5 The OTGW Classic (PIC) connection map is unchanged
- [ ] #6 A reply is posted in GitHub #747 once the repair is in a public beta
<!-- AC:END -->
