---
id: TASK-3605
title: 'Web UI: a check that the SAT message panel shows the most severe message first'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T10:05:19Z'
updated_date: '2026-12-23T06:41:49Z'
labels:
  - ux
  - webui
milestone: 2.0.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_sat_2026-12-20.md
priority: low
ordinal: 3601000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-20 finding 6. The five hints in #satMsgs (v2.html ~389-396) have a fixed markup order. First write a test with two or more active messages (room lost, push refused, OT lost, outside missing, CS not delivered) and see whether the order follows severity; change code only if the test shows a real ordering problem.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test activates every pair of messages and records the order shown, with the result in the task notes
- [x] #2 If the order is wrong for a pair, the test is red on the old code and green after the fix; if all pairs are right, the task closes with the test kept and no code change
- [x] #3 Severity order is written in the test header (OT lost and outside missing above room lost above CS not delivered above push refused), confirmed by the coordinator before any code change
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-21 red result (otgw-webui): tests/webui/sat-msg-order-3605.test.mjs (host test, no browser) reads v2.html and v2.js at a183c03f9 plus the uncommitted TASK-3607 edits, which do not touch #satMsgs. Markup order today: satRoomLost > satOtLost > satOutsideMissing > satPushRefused > satCsNotDelivered. Severity order (AC3, confirmed by the coordinator 2026-12-21): OT lost and outside missing, then room lost, then CS not delivered, then push refused.

Pairs of all ten, order shown: OT lost + outside missing = OT first (equal rank, either order accepted); OT lost + room lost = room first WRONG; outside missing + room lost = room first WRONG; OT lost + CS not delivered = OT first ok; OT lost + push refused = OT first ok; outside missing + CS not delivered = outside first ok; outside missing + push refused = outside first ok; room lost + CS not delivered = room first ok; room lost + push refused = room first ok; CS not delivered + push refused = push refused first WRONG. Result: node --test fails 1 of 3 (pairs wrong: 3), the two structure checks pass.

Method and limit: the three hints toggle only .hidden in v2.js (v2.js:8563-8568, 8715-8721) and never move, so the order a user sees is the markup order; the test checks the markup and that v2.js has no insertBefore/appendChild/prepend/before/after/replaceWith on the hints. It does not render the page; satWhyReasons() output below the panel is not covered. Next: reorder the five hints in v2.html (OT lost, outside missing, room lost, CS not delivered, push refused) in my stack, then the same test must be green; ux-designer is advisor.

2026-12-21 green result (otgw-webui): after the markup reorder in v2.html (OT lost, outside missing, room lost, CS not delivered, push refused) node --test tests/webui/sat-msg-order-3605.test.mjs passes 3 of 3; i18n-no-hardcoded 3/3 and no-em-dash-ui-strings 3/3 stay green; pytest tests/test_sat_cs_delivery, test_sat_enabled_once_3340, test_sat_follow_thermostat, test_sat_push_refused 103 passed 1 skipped. AC1 and AC3 ticked: the test enumerates all ten pairs and prints the order, the severity order is in its header and was confirmed by the coordinator 2026-12-21. AC2 stays open until the fix is committed; page tests sat-explain-state, sat-polish-3012 and sat-push-refused-hint need Chrome and are not run yet.

2026-12-22 otgw-webui, B2 evidence audit on the files of 7f052640f, logs and screenshots in OTGW-field-data/_comms/b2-bench/webui/: sat-msg-order-3605 red on 2765ee9ea~1 (2 pass, 1 fail), green 3/3; i18n-no-hardcoded 3/3, no-em-dash-ui-strings 3/3.

2026-12-23 otgw-docs, done sweep on Robert's order (typed 06:50, relayed by the coordinator). Tests named "rerun" ran this morning on 3b2ecd4ce, one file at a time.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: tests/webui/sat-msg-order-3605.test.mjs covers all ten pairs; the result is in the notes of 2026-12-21.
AC2: red on the old order (3 wrong pairs), green after the markup reorder (2765ee9ea, in beta.750); rerun today 3/3.
AC3: the severity order is in the test header, confirmed by the coordinator on 2026-12-21.
Not verified: the test reads the markup and does not render the page; the reasons list below the panel is not covered.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
