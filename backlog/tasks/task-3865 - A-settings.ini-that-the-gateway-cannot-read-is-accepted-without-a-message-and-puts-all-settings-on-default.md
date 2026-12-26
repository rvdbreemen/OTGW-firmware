---
id: TASK-3865
title: >-
  A settings.ini that the gateway cannot read is accepted without a message and
  puts all settings on default
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-25T18:07:08Z'
updated_date: '2026-12-26T11:29:33Z'
field_updated_at:
  status: '2026-12-26T11:29:33.622Z'
  assignee: '2026-12-26T02:36:46.962Z'
  content: '2026-12-26T11:29:33.622Z'
labels:
  - web
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3821000
workflow_history:
  - at: '2026-12-25T18:07:12Z'
    status: To Do
  - at: '2026-12-26T02:36:46Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T11:27:47Z'
    checked: {ac: [1]}
  - at: '2026-12-26T11:27:49Z'
    checked: {ac: [3]}
  - at: '2026-12-26T11:27:50Z'
    checked: {ac: [4]}
  - at: '2026-12-26T11:27:52Z'
    checked: {ac: [5]}
  - at: '2026-12-26T11:27:53Z'
    checked: {ac: [6]}
  - at: '2026-12-26T11:29:32Z'
    checked: {ac: [2]}
  - at: '2026-12-26T11:29:33Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A settings.ini that holds all settings on one line is taken without an error. After the restart every setting is on its default, also the MQTT broker. The old settings.ini is already replaced at that moment, so the settings are lost, unless the user has a copy.

Seen by otgw-bench-unit2 on an OTGW32 with 2.0.0-beta.895+ede7828, 2026-12-25 17:52 (build ledger, note of 18:24): all settings were on default for about a minute, with the MQTT broker homeassistant.local. The bench put the saved copy back.

How a user can get such a file: a program that saves JSON may put everything on one line. No report from a user is known.

Robert, interactive in the coordinator session, 2026-12-25, about 18:28: "In 2.0.0 vóór RC3". The order that came with it: such a file must be refused or reported.

What the code of dev 420d4a9eb does (read by otgw-docs, not run):
- The upload checks only whether the whole file arrived, then puts it in the place of settings.ini (settingsUploadCommit(), FSexplorer.ino:730).
- At the next start readSettings() (settingStuff.ino) reads the file line by line, into a buffer of 256 bytes. It skips a longer line without a message. With everything on one line nothing is read, and every setting keeps its default.
- From the same code: one line that is too long in a normal file loses only that setting, also without a message.

Limits: this is about a settings.ini that a user uploads. A file with a good form and wrong values is not part of it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A settings.ini with all settings on one line does not put the settings on default without a word: the gateway refuses it, or reports it before anything changes; a test on the real code is red on the old code and green on the fix
- [x] #2 When the gateway refuses a file, the settings.ini that was there stays as it was, also after a restart, and settings can still be saved
- [x] #3 The user sees on the page where the file was uploaded that it was not accepted, and why
- [x] #4 The same holds for a file without any known setting, for example an empty object or a text file with the name settings.ini
- [x] #5 A settings.ini that the gateway wrote itself is still accepted, with LF and with CRLF line ends, and so is one of 1.x and one of an older 2.0.0 beta; shown by a test
- [x] #6 Bench on a real gateway: the file on one line is refused or reported and all settings are equal before and after; a normal settings.ini is restored as before
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Read the uploaded settings.ini with the reader of readSettings() before it replaces the old file; refuse a file from which no hostname can be read.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 19:05, coordinator: implementer otgw-heap, build 924, before RC3.

Landed as beta.938. Cause: readSettings() reads line by line in a buffer of 256 bytes, skips a line of 255 bytes or more without a word and takes only the first key of a line. The gateway now answers 400 with the reason. A hand-made partial file without hostname is refused too. Host test: 6 of 24 red on the old code, 24 of 24 green. Criterion 6 is the bench. Evidence OTGW-field-data/_evidence/task-3865/.

Checked on beta.944. #1, #4 and #5: tests/test_migrate_settings_upload_guard.py on the real code (commit a8fcfddb0), 6 of 24 red on the old code, 24 of 24 green on the new code. #5 also with 17 settings.ini files that real gateways wrote, 3 of them by 1.x: all accepted, and every setting in them is read; run of 26 December, 24 of 24. The files hold passwords and stay local. CRLF line ends are in the same test.

#3 and #6: on an OTGW32 with beta.944, through the file page of the gateway. A file on one line and an empty file are refused with 400 and the message on the page; the stored file and all settings stay equal. The untouched download is accepted and all settings are equal after the restart. Source: OTGW-field-data/_builds/2.0.0-beta.944+10f66d4.md.

#2 is open on one point: after a refusal the stored file was read back and was the same, and a normal save worked, but the gateway was not restarted before another file was accepted. A short bench run is asked for.

Size, measured on the full build of beta.944 against beta.934, the eight RC3 tasks together: image 2365728 B, the same; static RAM 221020 B, 768 B lower.

#2, on an OTGW32 with beta.944: the file on one line is refused with 400 and the gateway is restarted at once, with nothing saved or uploaded in between. After the restart settings.ini is byte for byte the same, all 178 settings are the same and there is no crash log. A normal save after it works. Source: OTGW-field-data/bench-76/2026-12-26/944b/refuse.out.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A settings.ini that the gateway cannot read is refused with a message, and the old file stays. #1, #4 and #5: test_migrate_settings_upload_guard.py, 6 of 24 red on the old code, 24 of 24 green, also with 17 files of real gateways. #2, #3 and #6: bench on an OTGW32 with beta.944, file page of the gateway: refused with 400 and the message, settings equal, also after a restart; the untouched download is restored. Code: a8fcfddb0. evaluate.py --quick: 0 FAIL at the landing of beta.944.
<!-- SECTION:FINAL_SUMMARY:END -->
