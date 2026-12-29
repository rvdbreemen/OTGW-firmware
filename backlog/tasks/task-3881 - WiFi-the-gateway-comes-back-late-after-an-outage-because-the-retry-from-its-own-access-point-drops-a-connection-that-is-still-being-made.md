---
id: TASK-3881
title: >-
  WiFi: the gateway comes back late after an outage, because the retry from its
  own access point drops a connection that is still being made
status: Done
assignee:
  - '@otgw-dev'
created_date: '2026-12-25T23:01:50Z'
updated_date: '2026-12-29T09:16:31Z'
field_updated_at:
  status: '2026-12-29T09:15:32.704Z'
  assignee: '2026-12-26T09:39:59.888Z'
  content: '2026-12-29T09:16:31.074Z'
labels:
  - wifi
  - network
  - bug
milestone: 2.0.0
dependencies: []
references:
  - TASK-2933
priority: high
ordinal: 3837000
workflow_history:
  - at: '2026-12-25T23:01:53Z'
    status: To Do
  - at: '2026-12-26T09:40:02Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T04:27:12Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 5]}
  - at: '2026-12-29T09:15:32Z'
    from: In Review
    status: Done
    checked: {ac: [3, 4, 6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
After a longer WiFi outage the gateway runs its own access point and tries the home network every 5 minutes, for 30 seconds. When those 30 seconds are over and there is no complete connection yet, it disconnects, without looking whether the connection is being made at that moment (WIFI_AP_RETRY in networkStuff.ino:2009-2020, times at :1911-1912). The next try comes 5 minutes later.

Seen on the bench on 2026-12-25: an OTGW32 on 2.0.0-beta.895+ede7828 was blocked in the router from 23:11:54 to 23:23:56 and answered again at 23:29:08, 5 min 12 s after the block was removed. The gateway itself reports that it broke the last connection ("AP retry timeout" in the code, wifi_drop_self true) and that this last drop lasted 302 s. That the joining was still under way when the 30 seconds ended is inferred from this, not seen in a log. After a block of 4 minutes, a few minutes later, it was back within about 5 s.

Robert, interactive in the coordinator session, 2026-12-25, about 23:55, passed on by the coordinator: "Ja, in RC3". For otgw-dev.

Next to TASK-2933: that task is about the access point that stays up after the connection is back. Same state machine, so look at both, but TASK-2933 is not part of this task.

Points for the implementer:
- A connection has two steps: joining the access point, and getting an address. WiFi.status() only says connected after the second.
- A try that never succeeds must still end, so that the own access point stays usable for setting up the gateway.
- The bench trial needs a block in the router. That needs the permission of Robert for that day.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real state machine of loopWifi(), red on the old code: when the gateway has joined the access point but has no address yet at the end of the 30 seconds, it does not disconnect, and it goes on to the normal connected state when the address comes
- [x] #2 Host test: a try without any sign of a connection still ends, the own access point stays up and the next try comes; a join that never gets an address also ends, after a time that the notes name
- [x] #3 Bench .76, the same trial as on 2026-12-25 (a block of about 12 minutes, web page open): the time between removing the block and the first answer is in the build ledger next to the 5 min 12 s of beta.895, and the gateway did not break a connection that was being made
- [x] #4 In the same trial there is no restart and no crash log, MQTT is connected again and the settings are equal
- [x] #5 python evaluate.py --quick shows no new FAIL, and the other WiFi tests are green
- [x] #6 When no device is on the gateway's own access point, the gateway keeps trying the home network and does not disconnect at the end of a try. With a device on it, a try still ends after 30 seconds and the next one comes after 5 minutes. In both cases a join that is still waiting for its address gets 30 seconds more (criterion #1) and is broken off after that (criterion #2). Host test, red on the old code.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
#6 added. Robert, interactive in the coordinator session, 2026-12-26, about 08:06, passed on by the coordinator: "Ook blijven proberen (Aanbevolen)". Text by otgw-dev.

2026-12-26 otgw-docs: criterion 6 has a clearer text. The old one said that with a device on the access point "the 30 seconds and the 5 minutes stay as they are", which contradicted criteria 1 and 2. Robert, interactive in the BlueFlame session, 2026-12-26, about 09:51, passed on by the coordinator: "Ja, deze tekst".

Robert, interactive in the coordinator session, 2026-12-26, asked between about 19:47 and 20:04, passed on by the coordinator: "Wat 27 dec klaar is (Recommended)", to the question what happens with TASK-3705, TASK-3777, TASK-3779 and TASK-3881 in 2.0.0. The option said: what is done and tested on 27 December goes into 2.0.0; the rest goes to 2.0.1, with his waiver and as a known issue. So this task stays on 2.0.0 until the end of 27 December.

Robert, interactive in the coordinator session, 2026-12-26, before 20:17, passed on by the coordinator: "Ik ben niet thuis. Dus sla over of test zonder mij.", to the question about the trial of this task. Earlier that evening, about the bench: "Ja, allebei (Recommended)", which includes blocking the WiFi of the OTGW32 on the bench.

2026-12-26 otgw-docs: #6 is now TASK-3902 for 2.0.1, on the order of the coordinator, because the trial with a phone that it needs is skipped (words of Robert above). #6 stays in the list here, not ticked; #1 to #5 are what 2.0.0 needs.

beta.1011 (note of otgw-dev, 2026-12-26). What it does. A try from our own access point that has joined the network but has no address after its 30 s waits 30 s more, once (new state WIFI_AP_JOINED), and is then broken off. While the access point is open, loopWifi() also looks between two tries whether the WiFi core has made the connection by itself: the access point then closes in the next pass instead of at the next try. That is also what TASK-2933 asks for.

How long a join without an address can last. A join during a try: at most 60 s after the start of that try. A join that the core makes before the first try: until the end of that first try, so at most about 6 minutes after the access point opened. It is not broken off earlier, because a router whose DHCP server starts late then still gives the address and the gateway sees it at once.

Not in this commit. Criterion 6, searching without a pause while nobody is on the access point, went to TASK-3902 (2.0.1): it needs a trial with a real phone first.

Evidence. Old code = beta.944, the same state machine as beta.999. tests/test_wifi_late_return_3881.py runs the real loopWifi(). 7 tests green, one of them with 5 wrong variants that must fail; on the old code 2 of its 4 scenes fail. All 48 test files that touch the WiFi code green with the same network code on beta.999; on this base again: this test, test_wifi_clear_3759 (9) and test_wifi_deadlink (63). evaluate.py --quick: 114 checks passed, 1 warning (as before), 0 failed.

Not proven. The real driver and router: criteria 3 and 4 need the bench unit without a cable and a router that blocks or drops it.

On origin/dev in cb46d74c6 (RC4, beta.1017), 2026-12-27. The bench ran on beta.1014+f07e579; the firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9).

Evidence: tests/test_wifi_late_return_3881.py, 7 of 7 green on f07e5796e. #1: test_a_an_address_just_after_the_30_s; on the old code 2 of its 4 scenes fail, 5 wrong variants are refused. #2: test_an_attempt_without_a_join_ends_after_30_s_and_the_next_one_comes and test_a_join_without_an_address_ends_after_60_s. #5: evaluate.py --quick 115 passed, 0 failed, 1 warning on 5a677a4bd; the WiFi tests are green in the full round. #3 and #4 stay open: they need a block in the router. #6 is TASK-3902.

2.0.0 gate 2026-12-28 (otgw-docs): In Review, open #3, #4 and #6. Fix in RC4 (beta.1017, CHANGELOG TASK-3881; tests/test_wifi_late_return_3881.py 7 of 7). Class b: #3 and #4 bench trial on .76 (about 12 minute block, otgw-bench-tester) with build ledger line; #6 host test for the own-access-point retry behaviour (otgw-dev). Fits the 24 h window. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

2026-12-29 otgw-docs tick sweep: #3, #4 and #6 ticked; Done. Robert's yes for the router block, relayed by the coordinator, DM 1587388566395162635, verbatim: "1) toestemming router blok 2) bij dashboard. Beide akkoord dus". The block was run by the coordinator with wifi76.sh close/open on Robert's yes.

2026-12-29 #3/#4 on .76 (OTGW32, 2.0.0+4391a16, boot 610), ledger 2.0.0+4391a16 row 53 (09:59), evidence OTGW-field-data/bench-76/3881/: router block set 09:39:59, removed 09:52:05 (12 min 06 s); ping to .76 gone 09:39:59, back 09:57:05 (away 1026 s). Unblock to first answer 300 s = 5 min 0 s, next to beta.895's 5 min 12 s in the build ledger. Did not break a connection being made: wifi_drop_self false, wifi_drop_reason_name AUTH_EXPIRE, wifi_drop_last_reason_name ASSOC_FAIL, wifi_outages 1, wifi_drop_down_sec 1025. No restart (bootcount 610 before and at +5/+15/+40/+90 s; uptime kept going), crashlog available false. MQTT connected at +5 s and every check after. Settings equal (api/v2/settings JSON equal, settings.ini identical, 179 keys). Web page open in headless Chrome for the whole trial (09:38:57-09:59).

2026-12-29 #6 ticked as moved: the host test for the own-access-point retry behaviour lives in TASK-3902 (2.0.1); #1 to #5 are what 2.0.0 needed and are all ticked now.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
2.0.0 items #1-#5 met and #6 moved to TASK-3902 (2.0.1). #1/#2 host tests on the real loopWifi() (tests/test_wifi_late_return_3881.py 7/7, red on the old code); #3/#4 bench trial on .76 with a 12 min 06 s router block: unblock to first answer 5 min 0 s (beta.895 reference 5 min 12 s), no connection broken being made, no restart, no crash log, MQTT back at +5 s, settings equal; #5 evaluate.py --quick green. Ledger OTGW-field-data/_builds/2.0.0+4391a16.md row 53; evidence bench-76/3881/.
<!-- SECTION:FINAL_SUMMARY:END -->
