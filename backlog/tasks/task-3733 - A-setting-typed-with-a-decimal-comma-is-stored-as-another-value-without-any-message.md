---
id: TASK-3733
title: >-
  A setting typed with a decimal comma is stored as another value without any
  message
status: To Do
assignee: []
created_date: '2026-12-23T10:39:20Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 3700000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tester (indigo_light) reported that a setting typed with a decimal comma does not keep the value. Code reading, nothing run: the v2 page sends float settings as typed text, the firmware parses up to the comma ("0,69" becomes 0, then the range is applied) and answers 200, and the page keeps showing the typed value until the settings are fetched again.
Fields on the same path that the reading names, where a comma changes control: satcoefficient, the SAT presets, satflowoffset, satflameoffset, satminstartsetpoint, satmaxsetpoint, satpwmswitchmargin, satboilercapacity, satboilerefficiency, satminpressure, satmaxpressure, satmaxpressdrop, otdsetbacktemp, the min and max consumption, the area weights, solar, the summer threshold, modsup, pvboost.
Integer settings use a number field; what a browser hands over for "1,5" there is not verified. The SAT-graph observation in the same reading is not part of this task.
Facts, citations and a repair sketch: OTGW-field-data/_comms/reading_indigo_comma_2026-12-23.md (origin/dev 4405f8bed).
Start after RC1, done before rc2. Robert, interactive 2026-12-23 11:35: "Ja, vóór RC2 (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test on the real code with a comma as input is red on the old code and green on the fix: "0,69" is kept as 0.69
- [ ] #2 The same holds for every numeric field the reading names
- [ ] #3 A value with a decimal point still works
- [ ] #4 A wrong value (not a number) gives a visible message and does not change the stored setting
<!-- AC:END -->
