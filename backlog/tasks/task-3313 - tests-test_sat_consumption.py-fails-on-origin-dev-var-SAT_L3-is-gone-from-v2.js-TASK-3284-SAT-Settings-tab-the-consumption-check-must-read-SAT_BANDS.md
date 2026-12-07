---
id: TASK-3313
title: >-
  tests/test_sat_consumption.py fails on origin/dev: 'var SAT_L3' is gone from
  v2.js (TASK-3284 SAT Settings tab), the consumption check must read SAT_BANDS
status: Done
assignee: []
created_date: '2026-12-07T08:47:25Z'
updated_date: '2026-12-07T08:51:17Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1284000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
origin/dev 193f987cd: python tests/test_sat_consumption.py errors with ValueError substring not found at test_rest_ui_help_name_the_keys, because the SAT Settings tab commit (TASK-3284, 90b748952) replaced the SAT_L3 groups with SAT_BANDS and the test still sliced v2.js from 'var SAT_L3'. otgw-dev confirmed that origin/dev counts 0 for it too. Fix: the test checks that satminconsumption and satmaxconsumption sit in a SAT_BANDS group and are not in SAT_NOT_IN_FORMS (the real v2.js, no fixture); OTGW_V2_JS lets a mutant run point at an edited copy.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 tests/test_sat_consumption.py passes on the current v2.js and goes red when a consumption key is removed from SAT_BANDS or added to SAT_NOT_IN_FORMS
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
2026-12-07 otgw-webui. Own runs on origin/dev 193f987cd: the OLD test fails on the current v2.js (ValueError: substring not found at the 'var SAT_L3' slice, errors=1); the NEW test passes (python tests/test_sat_consumption.py: 10 tests OK). It reads the real v2.js: the keys sit in a SAT_BANDS group and not in SAT_NOT_IN_FORMS. Red on mutants through OTGW_V2_JS: key removed from SAT_BANDS -> AssertionError (failures=1); key added to SAT_NOT_IN_FORMS -> AssertionError (failures=1). No firmware change. NOT verified: the other nine tests in the file are unchanged and only re-run here (10/10), no device run.
<!-- SECTION:FINAL_SUMMARY:END -->
