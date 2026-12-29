---
id: TASK-3705
title: >-
  MQTT messages count as sent when MQTT refused them: SAT values, discovery
  configs, PIC settings and cleanups
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-22T09:17:44Z'
updated_date: '2026-12-29T13:05:05Z'
field_updated_at:
  status: '2026-12-29T13:05:05.551Z'
  assignee: '2026-12-26T19:24:10.474Z'
  content: '2026-12-29T13:05:05.551Z'
labels: []
milestone: 2.0.0
dependencies: []
references:
  - TASK-3703
priority: high
ordinal: 3681000
workflow_history:
  - at: '2026-12-26T21:32:09Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T04:27:07Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 6, 7]}
  - at: '2026-12-28T22:59:08Z'
    checked: {ac: [5]}
  - at: '2026-12-29T13:05:05Z'
    from: In Review
    status: Done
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
- [x] #1 Host test with the real helpers: a refused publish is offered again on a later pass, for every helper including the JSON blob; red on the old code, green on the fix
- [x] #2 Host test: an accepted publish is sent once, also when sendMQTTData() re-enters the helper
- [x] #3 Host test: while MQTT keeps refusing, the retries have a minimum interval, so they cause no burst and no log flood
- [x] #4 python evaluate.py --quick shows no new FAIL and fixed RAM stays within check_static_ram.py
- [x] #5 Field signal of a named public beta that carries the fix, read back and quoted here
- [x] #6 Host test with the real discovery code: a config that MQTT refused for memory is offered again and its id is not marked done; a config that does not apply is still passed; a config that never fits does not block the other ids. Red on the old code, green on the fix
- [x] #7 Items 3 to 7 of the list in the notes are fixed here with a host test each, or have their own follow-up task that is named here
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

2026-12-22, otgw-dev. The discovery part is handled in TASK-3703 (patch discovery-retry-v2-on-ab2e692ef, sha256 4d3981050809, goes into beta.731): a config that MQTT refuses is tried again on the next tick, 5 times in all, then given up. Tests: tests/test_discovery_drip_per_entity.py 13 of 13 on MSVC and g++; on ab2e692ef 5 fail and 1 gives an error. Bench on 731 is still open.

Two limits of that fix, recorded here on the coordinator's order. (1) Without PSRAM discovery waits while less than 26880 B is free (23808 + 3072), and that wait has no end. It shows as "[HEAP] drip id=N ok=0" at the first wait and in the number of pending ids. Not seen as a steady state: .76, 1.58 million log lines over about 19 hours and many builds, median 40324 B, 1.2 percent below the limit, 10 s in a row at most; one field unit without PSRAM, 26246 lines, lowest 49040 B. That is only two units.

(2) A config that was given up can be missing in Home Assistant for about a day, or longer when the daily re-announce is off. It goes out again after a restart of the unit, more than 5 minutes offline, a rediscovery by hand or by a settings change, or the daily re-announce; a Home Assistant restart does not do it. The log says "given up" and "incomplete", also with MQTT debug off. Decide here, after the bench figures of 731, whether an earlier retry is worth it.

Robert, interactive in the coordinator session, 2026-12-26, asked between about 19:47 and 20:04, passed on by the coordinator: "Wat 27 dec klaar is (Recommended)", to the question what happens with TASK-3705, TASK-3777, TASK-3779 and TASK-3881 in 2.0.0. The option said: what is done and tested on 27 December goes into 2.0.0; the rest goes to 2.0.1, with his waiver and as a known issue. So this task stays on 2.0.0 until the end of 27 December.

2026-12-26: from otgw-dev-2 to otgw-heap, order of the coordinator (20:17), planned as beta.1006.

2026-12-26, taken over by otgw-heap from otgw-dev-2 on the word of the coordinator (20:18). The change is on the RC4 stack as beta.1009 (40ad2f0fb), without TASK-3738. On the old code the new test shows 9 of 9 red, two of them on behaviour (92 of 104 SAT cases and 13 of 20 other cases); on the new code all cases are green. Not on a unit yet. Reported by otgw-heap.

Static RAM measured on 40ad2f0fb: 204264 B in total, with 8 B for this task by the sizes in the ELF (otgw-heap). Robert, 2026-12-26 about 22:16, interactive with the coordinator: "Ja, 3705 blijft (Recommended)". TASK-3705 may use 8 B of the approved 120 B of static RAM; the limit stays 204376 B.

Note of 2026-12-24 from the session that wrote the change, copied here by otgw-docs because it was never committed: "test_orphan_discovery_cleanup forbade the ok flag in runTopologyCleanupStep(). My reading of the reason: an OT ID that is refused every time would hold the TASK-648 migration for ever, so its end is never stored. Commit 54dd42ad3 (TASK-3582) added that rule and does not say this in words. The 3705 code tries an ID at most 30 times, 1 s apart, and then passes it. The test now requires such a limit and has three mutants that must fail: no limit, a limit of 255, and a second way to wait."

2026-12-27, tests/test_mqtt_refused_retry_3705.py. Old code (beta.1006): 9 of 9 red, two of them on behaviour: 92 of the 104 cases of the SAT helpers and 13 of the 20 cases of the other publishers; the other 7 are mutants that need the new code. Fix (beta.1009, 40ad2f0fb): 9 of 9 green. Per criterion: #1 all nine helpers and the JSON blob, a refused first value, change and heartbeat are sent later. #2 "sent once" cases and reentry/accepted_value_sent_once. #3 rate/at_most_one_try_per_2_s and no_new_try_after_500_ms. #7 items 3 to 7 of the list: the cases dallas/, retired/, pic/, boiler/ and topology/.

the discovery part came with TASK-3703 (f703d708d, beta.829): tests/test_discovery_drip_per_entity.py, cases memory dip, config that never passes, entity that does not apply, and incomplete id. On the old code (ab2e692ef) 5 failed and 1 gave an error (note of 2026-12-22 above); 13 of 13 green on beta.1014 (27 Dec 01:00) and on lane/rc4-land (27 Dec 01:59).

evaluate.py --quick on lane/rc4-land 5a677a4bd: 115 passed, 0 failed, 1 warning. Static RAM of beta.1017: 204360 B, limit 204376 B; this task uses 8 B.

On origin/dev in cb46d74c6 (RC4, beta.1017), 2026-12-27. The bench ran on beta.1014+f07e579; the firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9). The task stays In Review for criterion 5.

Evidence: OTGW-field-data/_evidence/rc4-stack/3705_red_green_and_93_files.log, stack.log; _evidence/rc4-full/result.txt and cfgsensors.log; _evidence/rc4-1017/evaluate_quick.log.

2.0.0 gate 2026-12-28 (otgw-docs): In Review, only #5 open (field signal of a named public beta carrying the fix). Fix in RC4 (beta.1017, CHANGELOG TASK-3705); beta.1017 and beta.1044 are public. Class b: dashboard-builder reads the field data of beta.1044 and quotes it here; do not tick before the quote exists. If no signal exists, Robert waives #5. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

Conditional waiver, not ticked yet (Robert, DM 1587189956592279563, 2026-12-28 ~20:25, verbatim: "Yes, waive these issues and move to 2.0.1"): item 9 in OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md covers TASK-3703 #7 and TASK-3705 #5 only if no beta.1044 field signal exists at the release; checked at the 24 h review. Do not tick before that check.

2026-12-28 23:55 CET, field signal for #5 (local field-data check, no public post). Named public beta carrying the fix: 2.0.0-beta.1017 (RC4; fix 40ad2f0fb in beta.1017). Unit: 3sbc (marceld91d, Original OTGW with LOLIN S3 Mini), build id 787be5e6. Window: first beta.1017 record 27 Dec 2026 12:01:47 UTC, last 28 Dec 2026 20:17:38 UTC (32.3 h; switched to beta.1044 at 20:18:24 UTC). Tester report: 27 Dec 2026 10:58 UTC, #beta-testing message 1586684657217314919, read back in OTGW-field-data/_comms/stable_field_reports_2026-12-26.md line 59: Original OTGW with a LOLIN S3 Mini, updated from beta.861 with the flash zip through /update, the settings the tester checked were kept, SAT runs normally with a real thermostat and boiler; follow-up 28 Dec in OTGW-field-data/_comms/reply_marceld91d_rc4_24h_DRAFT_2026-12-28.txt: "beta.1017 ran for a full day without trouble". Telemetry read-back: local pull 3sbc 28 Dec 18:30-20:15 UTC at OTGW-field-data/remote-telemetry/3sbcfozz2y/2026-12-28_2256_from-20261228T1830Z_to-20261228T2015Z: 258 records, only build 787be5e6, 9539 mqtt_pub events (2637 on sat/ topics), 104 health lines with max_block 65524 B and free_heap 115248-117000 B, 0 mqtt_conn drops, 0 rest 503, no consecutive duplicate sat publish. Limit: max_block stayed at 65524 B in the 1.8 h pull, so no MQTT refusal occurred and the retry path itself was not exercised; the report is a general 24 h tester report, not a refusal counter. Quoted as the field signal of a named public beta carrying the fix. Local: OTGW-field-data/_comms/3703_3705_field_check_2026-12-28.md.

2026-12-29 otgw-docs, bookkeeping pass: all 7 ACs already ticked, status set to Done.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All 7 ACs ticked. Refused publish is retried on a later pass for every helper, an accepted publish is sent once, retries have a minimum interval, evaluate --quick and static RAM within limits, the discovery config refused for memory is offered again. #5 field signal of named public beta 2.0.0-beta.1017: unit 3sbc (Original OTGW + LOLIN S3 Mini), 32.3 h from 27 Dec 12:01:47 UTC to 28 Dec 20:17:38 UTC plus the tester report of 27 Dec (limits recorded: no MQTT refusal occurred in that window, the retry path itself was not exercised by that report). Fix in beta.1017 (40ad2f0fb); 2.0.0 item.
<!-- SECTION:FINAL_SUMMARY:END -->
