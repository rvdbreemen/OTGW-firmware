---
id: TASK-3835
title: >-
  Every gateway can register once and after each firmware upgrade, from the web
  page
status: In Review
assignee:
  - '@otgw-heap'
  - '@otgw-webui'
  - '@otgw-ux-designer'
created_date: '2026-12-24T21:49:49Z'
updated_date: '2026-12-26T16:32:26Z'
field_updated_at:
  status: '2026-12-26T13:56:38.324Z'
  content: '2026-12-26T16:32:26.928Z'
labels:
  - telemetry
  - registration
  - webui
milestone: 2.0.0
dependencies:
  - TASK-3833
priority: high
ordinal: 3791000
workflow_history:
  - at: '2026-12-24T21:49:53Z'
    status: To Do
  - at: '2026-12-25T13:43:40Z'
    checked: {ac: [1, 3, 4, 5, 7, 8, 11, 12]}
  - at: '2026-12-25T16:28:45Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T17:20:51Z'
    checked: {ac: [6]}
  - at: '2026-12-25T17:25:47Z'
    checked: {ac: [9, 10]}
  - at: '2026-12-26T13:56:38Z'
    from: In Progress
    status: In Review
    checked: {ac: [2, 14, 15, 16, 17]}
  - at: '2026-12-26T16:32:26Z'
    checked: {ac: [13]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session, 21:51 on 2026-12-24: "Bouw statistiek verzameling in 2.0.0. Conform je voorstel vanuit de browser." The additions of that evening, 21:52 to 22:35, are in OTGW-field-data/_comms/robert_dm_answers_2026-12-22.md.

22:35: "8 ja": skipping the step in the wizard switches sharing off, also for the reports after an upgrade, until the user switches it on in Settings.

The browser of the user sends eight values and the telemetry id to our server. It is on unless the user switches it off, and nothing is sent before the user presses Continue or OK.

Design: OTGW-field-data/_comms/design-registration-statistics_2026-12-24.md; its first block, by the coordinator, wins where the two differ.

Owners: otgw-heap (storage and REST, directly after TASK-3833), otgw-webui (page), otgw-ux-designer (texts), otgw-bench-tester (bench).

Decided by Robert, interactive in the coordinator session on 2026-12-24, 22:52 and 22:55:
- Release candidate: "RC3 wacht erop". RC3 comes only when the registration is built and tested and the server is ready.
- How long a registration stays on the server: "24 maanden (Recommended)", counted from the last report of that id.
- The card on gateways that are already in use: "Knopje bovenin (Recommended)", a chip in the header.
- Texts and the name "registration": "Ja, zo goed (Recommended)", file OTGW-field-data/_comms/ux/spec_task3835_registration_2026-12-24.md. They replace part 7 of the design. The sentences about the 24 months and Discord were written after that yes, from these decisions.
- Where a user asks for removal: "Privébericht Discord (Recommended)", for registration and for remote telemetry.
- Boards without PSRAM: "Overal zelfde lijst (Recommended)", the same list on every board.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The wizard shows the step after the telemetry question and before the SAT question, with the switch on.
- [x] #2 Skipping (switch off) stores off; nothing is sent then or after an upgrade.
- [x] #3 A gateway in use shows the card until OK is pressed once, and never after that.
- [x] #4 No request goes to the server before Continue or OK.
- [x] #5 The body holds the fields of part 2 and no others; place at 0.1 degree or empty.
- [x] #6 The consent value is right in all five states and directly after an answer.
- [x] #7 After a 2xx the gateway stores the reported release; the next page load sends nothing.
- [x] #8 After an upgrade and after a downgrade one report follows without a question.
- [x] #9 Off survives a restart, OTA, filesystem flash, restored `settings.ini` and a posted settings dump. That dump also cannot answer the question for the user.
- [x] #10 A missing server path, no internet or a refusal does not delay or break the wizard.
- [x] #11 Settings > System shows the switch, the id and the last reported release, also without PSRAM.
- [x] #12 Telemetry opt-in, consent text and `consent_ver` are unchanged.
- [x] #13 Every rule has a red and green test; the size gates pass.
- [x] #14 When the user switches off, closes the card with Escape or a click outside it, and opens it again, the switch is still off and the line below it says "Nothing is sent. You can turn this on later in Settings > System."
- [x] #15 When the user switches off and presses OK, and the gateway does not store it (refused, or accepted but never stored), the error message shows, the button comes back, and its card has the switch off; OK then posts statistics = false again and nothing goes to the server
- [x] #16 The first opening of the card after a page load has the switch on, as now; closing the card without OK stores nothing
- [x] #17 A page test for #14 and one for #15 fail on the page of beta.895 and pass on the change
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-25 02:00, on the six new texts of the registration in Dutch and English: "Ja, alle zes (Recommended)".

Robert, interactive in the coordinator session, 2026-12-25 00:54, on the text reg.seen: "Ja, deze zin (Recommended)". The sentence: "De server ziet ook je internetadres, je besturingssysteem, en het type, de versie en de taal van je browser." If a phone turns out to send its model too, that is added.

otgw-heap, 2026-12-24 (gateway part, beta.876, not built and not on a unit yet): StatisticsShare.h keeps the switch and the last registered release in NVS, namespace statistics; the loop task writes, the settings answer changes only after the write succeeded. The contract with the page is at the top of the design file and in docs/api/README.md.

Test tests/test_statistics_share_3835.py: 15 of 15 green on the real code, none skipped. 17 copies with one rule broken each: all 17 red. It covers the gateway side of AC9 (off survives a restart and an update, a posted copy of the settings changes nothing and does not answer the question, settings.ini does not know the keys) and of AC13. The filesystem flash, the OTA and the restored settings.ini on a real gateway are still open for the bench. No criterion is ticked, the page part is needed for each.

A store that cannot be read: the three keys stay out of the settings answer, so the page asks nothing and sends nothing; the test shows it, and that the earlier No is back after a good read. Two older tests (TASK-3733, TASK-3782) failed first because they cut the source around the new function; the function moved up and they pass again (12 and 18).

otgw-heap, 2026-12-25 (beta.886, repair on beta.876 after a remark of otgw-architect; not built and not on a unit yet): a reset of the telemetry ID now clears the last registered release first and makes the new ID after that. When the release cannot be cleared, the ID stays as it is. A power cut in between registers the old ID at most once more; before, a new ID could count as registered already and stay unregistered until the next version.

Evidence of beta.886: test_remote_telemetry_id_at_boot_3833.py 10 of 10 and test_statistics_share_3835.py 15 of 15 green, none skipped. The order of beta.876 makes exactly test_8b red; clearing between the removal of the old ID and the new one makes test_8b red too (and test_8). 17 of 17 copies with one rule broken are red. evaluate.py --quick: 113 passed, 0 warnings, 0 failed.

otgw-webui, 2026-12-25: page unit 1 is beta.894 (first written as beta.877 on an older base): what is sent and when, nothing visible yet. The report leaves through a worker from a data: URL, so the server gets Origin null and not the address of the gateway. Results on beta.877: registration-3835.test.mjs 13 of 13 green; 11 of 13 red on the page before the change; a copy with a plain fetch and a copy with a blob worker are both red on R2, so the test sees when the address of the gateway goes along. A page with the same worker worked in Chromium, WebKit and Firefox on the laptop. On beta.894 itself only v2-undefined-names has run (2 of 2); the page tests run on the tree with beta.895. Not verified: a real gateway, the real server, a phone. No criterion is ticked.

beta.895 (page, 2026-12-25): wizard step after remote telemetry, one-time card behind the header chip for a gateway that was set up before, and the card in Settings > System. Page tests on this commit's page: 216 results, all green in the end. registration-3835 13/13, registration-ui-3835 19/19, registration-phone-3835 10/10 (five languages, light and dark, 390 and 375 px).

The two last files were red first (10:25 and 10:30): ten of ten and six tests of the Settings card. Cause: the fake gateway sent no visible setting of the System group, so the page left out that group and the card with it. Seen in the running test page: the rail had only MQTT, Behavior and SAT. A real gateway always sends hostname (restAPI.ino, addStr hostname). The test data now has that row; the page did not change. NOT verified: a real gateway, the real server, a real phone; no native reader for de, el and it.

Bench on an OTGW32 without PSRAM, 2026-12-25 13:50 to 14:26, trial build 2.0.0-beta.895+ede7828: 7 of 7 checks PASS (build ledger of that build, line of 14:26). Seen there: the three new settings start as false, false and empty; a wrong or missing source is refused; no request goes to the server before OK is pressed; the answer, also "off", stays after a restart and after the filesystem image was written again; when the server cannot be reached the page goes on working and shows "Not sent yet". 15 minutes of soak: 90 of 90 answers, no restart.

Not tested on a unit: a report that arrives (#7), a report after an upgrade or a downgrade (#8), of #9 a firmware update with "off" stored, a restored settings.ini and a posted settings dump, and the step in the wizard (#1, #2).

No criterion is ticked by this note. The code is on dev (ede7828c9).

Robert, interactive in the coordinator session, 2026-12-25 14:29:
- On publishing beta.895 while the server for the registration is not live (ADR-401): "Eerst server live". The public beta waits for the server, and the live step on the server needs a yes of its own. This replaces the earlier answer "Nee, wel publiceren", whose question did not name ADR-401.
- On naming the registration in the release text: "Ja, kort noemen (Recommended)".

2026-12-25 otgw-docs, evidence opened and read back. The code is on dev: 18101c998 (beta.876), ae904042e (beta.886), c65875241 (beta.894) and 45cd77852 (beta.895). Page tests on the page of beta.895: registration-3835 13 of 13, registration-ui-3835 19 of 19, registration-phone-3835 10 of 10. No test sent anything to the real server.
#1: W1 (switch on by default) and W3 (between remote telemetry and SAT).
#3: C1 and C3. The bench saw it too: the button is gone after the answer.
#4: W1 and C1. On an OTGW32: 0 requests to the server with the card open for 45 s and OK not pressed.
#5: R1 (the exact fields), S4 (the list on the screen names every field) and R4 (place at 0.1 degree or empty).
#7: R1, with a stand-in for the server.
#8: R1 and R6 (downgrade), in the page only; no unit was upgraded or downgraded.
#11: S1, also without PSRAM. The bench read the card on an OTGW32 without PSRAM. The last reported release was not seen there, because nothing was reported.
#12: the change does not touch the consent texts, consent_ver or the opt-in.

Open:
#2: when the user switches off in the short time between the last reading of the settings and the sending, one report can still go out. The repair is build 916.
#6: the five states are tested (R1 and R3). The value directly after an answer (telAnswer in regConsent()) has no test that I found.
#9: not done on a unit: a firmware update with "off" stored, a restored settings.ini and a posted settings dump.
#10: a refusal and no answer are tested for the report (R10), not while the wizard is open.
#13: waits for the tests of #2 and #6.

2026-12-25 otgw-docs: v2.0.0-beta.895 is public since 17:24 and carries this. What was proven in the field today, evidence opened and read back:
- One real registration from a real browser: visible Chrome, Original OTGW with S3 module and PSRAM, live server, full build 2.0.0-beta.895+ede7828. OK pressed at 17:03:55; the settings went from false/false/empty to true/true/2.0.0-beta.895; the page said "Registered with 2.0.0-beta.895"; 0 page errors. Switched off at 17:04:06, the page said "Off. Nothing is sent." File: OTGW-field-data/bench-63/895/reg/register.out.
- The server had exactly one new row for it, created at 17:03:56, with the 11 fields of the list and only a row id and a time added by the server, no internet address. Release and board type match what the server knew of the gateway. Read by dashboard-builder on the live server. File: OTGW-field-data/_evidence/task-3836_2026-12-24/live_first_browser_report_1225_1703.txt.
- 15.55 minutes on the Original OTGW with the page open: 31 of 31 samples, no restart, MQTT connected in every sample (ledger 2.0.0-beta.895+ede7828, 17:20).
This supports #3, #4, #5, #7 and #11, which were ticked before on tests.
Not proven: a second page load without a second row, a phone browser, and the report after a firmware update. The consent value in the row was not compared with the setting on the gateway. The run had no real OpenTherm traffic.
#2, #6, #9, #10 and #13 stay open for the reasons given above.

2026-12-25, otgw-ux-designer: #14 to #17 are added for build 916 (otgw-webui). Robert, interactive in the coordinator session, 2026-12-25 18:06, on the registration card that forgets "off": "Ja, in 916 vóór RC3 (Recommended)".
The fault: the card behind "Register gateway" sets the switch to on at every opening (v2.js:11630 and 11646 of 342db73a6). Someone who chose off and opens the card again, or tries again after a failed save, sees "on"; OK then registers the gateway against the earlier choice. Without OK nothing is sent. Found by reading the code, not reproduced in a browser.
Limit: the choice is kept while the page stays open, not after a reload. No text changes. Test C4 in tests/webui/registration-ui-3835.test.mjs covers a failed save only with the switch on.

2026-12-25 otgw-docs, evidence opened and read back. #6: PASS by otgw-bench-63 on an Original OTGW with S3 module and PSRAM, 2.0.0-beta.895+ede7828 (build ledger, line of 18:20). The page came from the gateway, the server was a stand-in, so nothing was registered. The consent value was right in 11 of 11 cases:
- Five states: no PSRAM = not_possible; never asked = not_asked; No = no; Yes = yes; Yes to an older text = not_asked.
- Six times directly after an answer (the question in the header, the card in Settings, the wizard; yes and no each). The health answer kept the old value on purpose, so only the answer itself could give the right value.
In the first run 4 of the 11 cases were invalid by a fault in the test setup; they were repaired and passed in the second run.
Limit: the states other than Yes were made in the test browser, and the answers were not stored on the gateway, because remote telemetry of that unit may not be switched.
Files: OTGW-field-data/bench-63/3835ac6/ (criteria.md, consent.mjs, run1.out, run2.out).
#13 still needs a page test in the repository for the value directly after an answer: this script runs only on the bench.

2026-12-25 otgw-docs, evidence opened and read back. Measured by otgw-bench-unit2 on an OTGW32 without PSRAM, full build 2.0.0-beta.895+ede7828, one run per route (build ledger, lines of 18:24; OTGW-field-data/bench-unit2/3835/). A stand-in took the place of the server, so nothing was registered.
#9: "off" stayed after a posted settings dump that said on, a restored settings.ini that said on, a restart, the filesystem image, the app over WiFi, and an update from beta.803 to beta.895. After each of the six the page was open for 76 s or more: 0 requests. The dump and the settings.ini were also tried on a gateway that was never asked: the question stayed open. That last check stands only in the ledger line, it has no output file of its own.
Limit of #9: the dump was posted without the passwords, the network, the host name, the telemetry and the board mode.
#10: with the server answering 404 or 403, with a name that cannot be found (stands for no internet) and with a server that never answers, the wizard was done in 431 to 652 ms, against 456 ms with the switch off. No error message, the dashboard opened, the page said "Not sent yet".
Limit of #10: the question had been answered with "off" before these runs.
Also proven now: a second page load sends nothing. One report was stored; a new page load, and one after a restart, gave 0 requests.
Still open on a unit: a report after an update between two versions that both have the registration.
#2 stays open: the wizard with the switch off sent nothing, but the short time in which a report can still go out is in this build; the repair is build 916. #13 to #17 wait for build 916.

2026-12-25 otgw-docs, addition on #9: the check on a gateway that was never asked does have files. The saved settings from before and after it (bench-unit2/3835/at895, neverasked, restored and na2, settings.local.json) all hold off, not asked and an empty release, over the starts 75 to 78. The same rule is tested on the real code in tests/test_statistics_share_3835.py, 15 of 15.

2026-12-26 otgw-webui, build 916 (page part, version in the commit of this note): the card behind "Register gateway" keeps the last position of its switch while the page is open (regAskOn), also after a save that failed. The last choice "off" on this page holds back a report that is already being prepared (regOff), from the card, from Settings > System and from the wizard. Tests on the repair, headless Chrome, no real server: registration-ui-3835 25 of 25, registration-3835 13 of 13, registration-phone-3835 10 of 10.

Red and green for build 916. On the page of beta.895 exactly four cases are red: C5 (#14, #16), C6 (#15), S7 (#2, from Settings) and S8 (#2, from the wizard run again). W7 (#10: 404, 403 and no answer while the wizard is open) and W8 (#6: the answer about remote telemetry of a moment ago is in the report) are green on beta.895 too, so they are proven with two broken copies: a page with a message after a refused report makes only W7 red, a page without the line for the latest answer makes only W8 red.

Known and not repaired, read in the code and not tested: a settings answer that was made before the click on "off" but arrives later can show the switch as on until the next read. Nothing is sent, because the choice on the page counts. Not tested: a real gateway with build 916.

2026-12-26 otgw-webui: an independent review of the landing stack found that "off" chosen in the wizard, when the gateway did not store it, came back as "on" in the header card. Nothing was sent without OK. Repaired in regAnswer() and in the commit of the wizard; new test case W9 in registration-ui-3835.

Tests on this page, 2026-12-26: registration-3835 12 of 12 cases and registration-ui-3835 23 of 23 cases green (13:28 and 13:30). On the page before this repair only W9 is red ("off does not turn into on", true instead of false), the other cases are green. Before that, registration-phone-3835 was 10 of 10 green (12:04). Not tested: a real gateway.

2026-12-26 otgw-docs, logs opened and read, on dev in 9a21cc848 (beta.986) and fecbd7c81 (beta.989). Green on the RC3 pages: registration-3835 12 of 12, registration-ui-3835 23 of 23, registration-phone-3835 10 of 10 on c5e4d3768 (14:52, a simulated phone in Chrome, five languages, light and dark). Red on the page of beta.895 (OTGW-field-data/_builds/artifacts-b2b/tests-895/916-ui-old.log): C5, C6, S7 and S8, the other cases green. Red on the page before beta.989: only W9. #2: W2, C2, S2, S7, S8, R7 and R9. #14 and #16: C1 and C5. #15: C6 tries both cases, refused with 409 and accepted but not stored. #17: C5 and C6. Open: #13, the size gates need the end build. Not tested: a real phone, and this version of the page on a gateway.

2026-12-26 otgw-docs, #13: the size gates pass on the build 2.0.0-beta.999+0cbe961: image 2368512 B (limit 2376335), static RAM 213316 B (limit 221020), LittleFS 480 KiB, budget OK (build ledger, 16:40). Red and green per rule: the notes above, with W8 and W9 of registration-ui-3835. Sizes of the web work: image 2366928 B on beta.985 and 2367376 B on beta.994, 448 B for nine commits together, six of them for TASK-3835, TASK-3854, TASK-3880, TASK-3791 and TASK-3840; static RAM equal. Not measured per task.
<!-- SECTION:NOTES:END -->
