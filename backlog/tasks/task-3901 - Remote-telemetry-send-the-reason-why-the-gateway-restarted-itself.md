---
id: TASK-3901
title: 'Remote telemetry: send the reason why the gateway restarted itself'
status: Done
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-26T19:19:49Z'
updated_date: '2026-12-30T23:58:02Z'
field_updated_at:
  status: '2026-12-30T23:58:02.924Z'
  content: '2026-12-30T23:58:02.924Z'
labels:
  - telemetry
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3857000
workflow_history:
  - at: '2026-12-26T19:19:53Z'
    status: To Do
  - at: '2026-12-27T04:27:24Z'
    from: To Do
    status: In Review
    checked: {ac: [1, 2, 3, 4]}
  - at: '2026-12-27T07:49:46Z'
    checked: {ac: [5]}
  - at: '2026-12-30T23:58:02Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A restart by the firmware itself is reported as "Software reset", whatever the cause: an update, the nightly restart, the user, or a network fault. The firmware already keeps its own reason text over the restart (g_rtcRebootReason, read once at the start by captureRebootReason() in helperStuff.ino), but remoteTelemetryEvBoot() (RemoteTelemetryDevice.h) sends the third field of the event EV_REBOOT empty. So 4 restarts in the telemetry of 5 days could not be explained.

The dashboard now counts every filled third field as a crash. Its change therefore comes first; that part is for dashboard-builder and putting it live needs a separate yes of Robert.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a restart by the firmware the third field of EV_REBOOT holds the stored reason text. After a power-on, a crash or a watchdog reset it is empty. Host test on the real code, red on the old code
- [x] #2 The texts that can be sent are listed in the notes with file:line. They are fixed texts of the firmware, without a name, an address or a setting of the user
- [x] #3 The dashboard no longer counts a filled reason text as a crash before a build with this change reaches gateways with telemetry on
- [x] #4 A run on a gateway with telemetry on: a restart from the web page arrives at the collection point with its reason text
- [x] #5 python evaluate.py --quick shows no new FAIL and the telemetry tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-26, before 20:17, passed on by the coordinator: "Ja, in 2.0.0 (Recommended)". For otgw-dev-2; the dashboard part is for dashboard-builder, and making it live is asked separately. The criteria are a proposal of otgw-docs.

ADR-302 already names reboots as something that is collected. The implementer checks whether the reason text fits in that line or needs a word in the text about what is sent. Analysis: OTGW-field-data/_comms/stable_telemetry_2026-12-26.md (local).

Evidence per criterion. #1 (After a restart by the firmware the third field of EV_REBOOT holds the stored reason text): tests/test_remote_telemetry_restart_reason_3901.py, red on the code before, red on a version that keeps the text after a crash, 5 of 5 green on the new code. #2 (The texts that can be sent are listed): see the note below; a test turns red when a call passes anything else. #3 (The dashboard no longer counts a filled reason text as a crash): dashboard 0.14.2, live since 2026-12-26 20:51 (dashboard-builder). #4 (A run on a gateway with telemetry on): the Original OTGW with an S3 module (with PSRAM), see the note below.

The 13 texts that can be sent, all fixed texts of the firmware, lines on cb46d74c6. FSexplorer.ino:900 "User reboot (/ReBoot)"; FSexplorer.ino:922 "Reset wireless settings"; OTGW-ModUpdateServer-esp32.h:559 "[OTA] Rebooting..."; OTGW-ModUpdateServer-esp32.h:583 "[OTA] handover to safeboot"; OTGW-firmware.ino:323 "DIYLESS board mode on a module that is not a LOLIN S3 Mini: back to auto"; OTGW-firmware.ino:1115 "[nightly] scheduled restart"; networkStuff.ino:434 "WiFi: configured through the config portal"; networkStuff.ino:1210 "Ethernet: link up but no traffic"; networkStuff.ino:1345 "Ethernet: app starved, no progress"; networkStuff.ino:1477 "WiFi: app starved, no progress"; networkStuff.ino:1481 "WiFi: connected but no traffic"; networkStuff.ino:1668 "Ethernet: cable back without an address"; networkStuff.ino:2081 "WiFi: too many reconnect failures".

Run on the Original OTGW with an S3 module (with PSRAM), beta.1014+f07e579: two restarts from the web page, records of 2026-12-26 23:46:52 and 2026-12-27 00:13:46, both arrived as "Software reset" with the reason "User reboot (/ReBoot)" and were not counted as a crash (dashboard-builder, 00:42). Not seen on a unit: a crash or a power-on, where the text must be empty, and the other 12 texts. Those are host tests only.

docs/telemetry/field-list.md is updated. consent_ver is unchanged: the field was already on the list and was always empty. Static RAM: +0 B.

2026-12-27, landed on origin/dev in cb46d74c6 (RC4, beta.1017). The bench ran on beta.1014+f07e579. The firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9). Full test round: OTGW-field-data/_evidence/rc4-full/result.txt and _evidence/rc4-1017/PROOF_RC4.md; five test files were stopped by Windows Defender and count as not run there (rc4-full/DEFENDER_BLOCKED.md).

#5 stays open: evaluate.py --quick shows no FAIL (115 passed), but test_remote_telemetry_optin_state.py was stopped by Windows Defender in the full round. It was green on 2026-12-26 at 22:39; whether that counts is a question to Robert.

Robert, interactive 08:47 on 2026-12-27, about the 5 test files that Windows Defender stops: "Ja, eerdere telt (Recommended)". So the earlier green result with the same compiled text counts for RC4; the comparison per file is in OTGW-field-data/_evidence/rc4-full/DEFENDER_BLOCKED.md. #5 ticked with that: test_remote_telemetry_optin_state was 22 of 22 green on 26 December at 22:39 on 7cb9180eb. The other telemetry tests are green on f07e5796e, and evaluate.py --quick shows no FAIL (115 passed). This file did not run on the code of beta.1014 or beta.1017 itself.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
After a restart by the firmware, remote telemetry now carries the reason text. In v2.0.2, first public in 2.0.0-beta.1017.

#1: tests/test_remote_telemetry_restart_reason_3901.py, red on the old code, 5 of 5 green now; it also shows the empty text after a power-on, after a crash and when no reason was stored. A watchdog reset has no case of its own.
#2: the 13 fixed texts are in the notes with file:line; a test turns red when a call passes anything else.
#3: dashboard 0.14.2, live since 2026-12-26 20:51.
#4: two restarts from the web page of the Original OTGW with an S3 module arrived at the collection point as "Software reset" with "User reboot (/ReBoot)" and were not counted as a crash (ledger of beta.1014+f07e579, 2026-12-26 23:52, and the note of 00:42).
#5: evaluate.py --quick shows no FAIL (115 passed) and the telemetry tests are green. test_remote_telemetry_optin_state.py counts on its earlier green run (22 of 22), on the words of Robert, interactive 2026-12-27 08:47.

Not seen on a unit: a crash or a power-on, and the other 12 texts.
<!-- SECTION:FINAL_SUMMARY:END -->
