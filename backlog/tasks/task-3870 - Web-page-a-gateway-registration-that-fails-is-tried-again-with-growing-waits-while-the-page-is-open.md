---
id: TASK-3870
title: >-
  Web page: a gateway registration that fails is tried again with growing waits
  while the page is open
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-25T20:48:49Z'
updated_date: '2026-12-27T04:27:09Z'
field_updated_at:
  status: '2026-12-27T04:27:09.407Z'
  assignee: '2026-12-25T21:17:35.299Z'
  content: '2026-12-27T04:27:09.408Z'
labels:
  - webui
milestone: 2.0.0
dependencies:
  - TASK-3835
references:
  - >-
    docs/adr/ADR-401-the-web-page-registers-a-gateway-at-the-collection-point-once-and-after-every-firmware-change-on-unless-the-user-switches-it-off-amends-adr-302-adr-318-adr-337-and-adr-362.md
priority: high
ordinal: 3826000
workflow_history:
  - at: '2026-12-25T20:48:58Z'
    status: To Do
  - at: '2026-12-25T21:17:35Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T04:27:09Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 6, 7]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Order of Robert, 2026-12-25 21:45, typed: "Zorg dat als een registratie bij de backend niet gelijk lukt. Dat je het blijft proberen elke paar minuten in de webapplicatie".

What the page does now (read on 59a3258bc, not run): maybeRegister() in data/v2.js sends once per page load. After a failure regSent stays true, so nothing is tried until the page is loaded again or the user turns sharing on again. The 8 tries of 15 seconds (REG_TRIES, REG_AGAIN_MS) are only for the time before the first send, when the values of the gateway are not complete yet.

What changes: while the page is open and sharing is on, a failed report is followed by a new attempt after 1 minute, then after 3, 5 and 10 minutes, and after that every 15 minutes. An accepted report is kept in the browser first and then written to the gateway.

This replaces "every 5 minutes" of 2026-12-25. Robert, typed in the coordinator session, 2026-12-26 10:38: "...dat hij een back-off doet, dat hij het binnen een minuut nog een keer probeert en daarna na 3 minuten en daarna na et cetera" / "pas als het backend registratie gelukt is, mag je proberen het weg te schrijven op firmware settings" / "Dat mag trouwens ook in de browser storage opgeslagen worden." The waits of 5, 10 and 15 minutes come from the coordinator.

A failure is: the server does not answer, the server refuses, or the time runs out. A report that the server accepted is not sent again when the gateway does not store the version in statisticsreported: then only the writing to the gateway is repeated.

For the design:
- ADR-407 (Accepted) amends ADR-401 and says every 5 minutes. ADR-415 by otgw-architect amends ADR-407 with the new waits and the browser storage.
- Web page only. No change in the firmware or on the server.

Milestone 2.0.0, before RC3. For otgw-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a failed report the page tries again after 1, 3, 5 and 10 minutes and then every 15 minutes, as long as it is open. Tested for each kind of failure: no answer, a refusal and a timeout, and for the whole row of waits
- [x] #2 The attempts stop after a good answer whose version is stored, and they stop when sharing is switched off, also when that is done in another browser
- [x] #3 Nothing is sent while sharing is not on, before the first attempt and before every later one
- [x] #4 Two attempts never run at the same time in one page, also when the user turns sharing on while an attempt runs or waits
- [x] #5 The host or browser test for these rules is red on the code before the change and green after it; the existing registration tests stay green
- [x] #6 ADR-415 by otgw-architect, which amends ADR-407 (growing waits, the accepted report is kept in the browser), is Accepted by Robert before the code lands
- [x] #7 After a 2xx answer of the server the page first keeps the accepted version in localStorage and then writes it to the gateway (statisticsreported); before a 2xx answer it writes neither. When the browser already knows that the running version of this gateway was accepted, also after a reload of the page, it does not send the report again and only writes the version to the gateway. Tested, also with a gateway that does not store the version
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: title, description, criteria 1 and 6 changed and criterion 7 added, on the order of Robert of 10:38 (text in the description), passed on by the coordinator at 10:43.

Old criterion 1: After a failed report the page tries again every 5 minutes as long as it is open. Tested for each kind of failure: no answer, a refusal, a timeout, and an accepted report whose version is not stored in statisticsreported.
Old criterion 6: A new ADR by otgw-architect that amends ADR-401 (one attempt per page load, no report on a timer) is Accepted by Robert before the code lands. That was ADR-407, Accepted on 2026-12-25.

For ADR-415 to settle: localStorage belongs to the address in the browser and not to the gateway, so the kept value needs something that tells which gateway it is; what the page does when the browser has no localStorage; and which waits hold for the writing to the gateway.

2026-12-26 otgw-webui, page change, version in the commit of this note. ADR-415 lands with it, text unchanged. #1: R10 (404, 403, 429, 500 and no answer; the page ends its own wait after 6 s, so no answer and a timeout are the same case) and R19 (waits 1, 3, 5, 10, 15, 15; a new page load starts at 1). #2: R10, R12 and S9. #3: R12, R13 and R23. #4: S9 (on during a wait) and S12 (on during a report). #7: R11, R20, R21, R22 and R26.

#5, green on the change: registration-3835 28 of 28 cases (22 at 18:31; in the other 6 Chrome did not start, and those 6 were green at 18:48) and registration-ui-3835 27 of 27 (18:42). Red: on the page of beta.999 17 of the 18 retry cases (19:06); R15 is green there because waiting for a page in view is old behaviour.

An independent review before the landing found that the page could send without consent: a gateway that cannot read its choice, or that runs older firmware, leaves the three keys out, and the page kept the "on" of before. Missing keys now count as no answer (R23). Also repaired: a gateway that is still not ready after the 8 quick looks now follows the rules for a failure (R24); a device info request that never gets an answer no longer blocks later attempts (R25); storing that gets no answer follows the same waits (R26). R23 to R26 are red on the page before the repair; S12 is red on a copy without the rule of one attempt at a time.

Known limit of ADR-415 point 4: browser A reported 900, browser B reported 901, then the gateway goes back to 900. Browser A still holds 900 and sends nothing, so the server keeps showing 901 until a version is reported again. Found in a simulation, not on a gateway. Accepted by otgw-architect: rare, and the number of gateways stays right.

Known limit, older than this change: when the gateway stores "on" later than 10 seconds after the click, the page says that saving failed and does not report until it is loaded again. Not tested: a real gateway, the real server, a browser other than Chrome.

2026-12-27 otgw-webui, repair in beta.1017 of a fault of beta.1005, never in a public beta. When the settings did not load at the start, the page asked for them again after 8 tries, also in a hidden tab. That answer starts the requests for the Bluetooth sensors and the 1-Wire labels, two at the same time; a hidden tab may have one. Now a hidden tab waits without a request, and asks again once it is in view.

Found by otgw-heap in the test round of RC4. Red: hidden-tab-keeps-data-3854 on f07e5796e, 4 of 11 cases, log OTGW-field-data/_evidence/rc4-full/hidden-tab-keeps-data-3854.test.mjs.log (01:19). Green on the repair: 11 of 11 (01:44), and in registration-3835 R18, R24 and the new case R27 (01:45). R27 is red on f07e5796e: 3 requests for the settings while hidden (01:46). The other Chrome tests on beta.1017 are run by otgw-heap in the round of RC4. I had not repeated that test after the change of beta.1005. otgw-heap read the repair and agreed. Not tested on a real gateway.

On origin/dev in cb46d74c6 (RC4, beta.1017), 2026-12-27. The bench ran on beta.1014+f07e579; the firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9). Commits of this task: 6343a71db (beta.1005) and its repair 322dde92c (beta.1017).

Evidence for the criteria, 2026-12-26, headless Chrome with a server and a gateway imitated by the test. #1: registration-3835 R10 (404, 403, 429, 500 and no answer; the page ends its own wait after 6 s, so no answer and a timeout are the same case) and R19 (waits 1, 3, 5, 10, 15, 15). #2: R10 and R12, registration-ui-3835 S9. #3: R12, R13 and R23. #4: registration-ui-3835 S9 and S12; S12 is red on a copy without the rule. #6: ADR-415 is Accepted, commit 8dcf25123, directly before the code. #7: R11, R20, R21, R22 and R26. Logs: OTGW-field-data/_builds/artifacts-b2b/tests-stack, labels 3870n, 3870six, 3870two and 3870old.

#5: red before, 17 of the 18 retry cases on the page of beta.999. Green after, on beta.1017 in the full round of 2026-12-27: registration-3835 30 of 30 and registration-ui-3835 30 of 30, no skips (OTGW-field-data/_evidence/rc4-1017/result.txt, 03:55 and 02:58). hidden-tab-keeps-data-3854 is 11 of 11 there.

Size (ADR-407 asks for it), figures of otgw-dev-2, 2026-12-26: beta.1000 image 2363920 B, static RAM 204256 B; beta.1005 image 2365872 B, static RAM 204272 B. That is the growth of five versions together (TASK-3859, TASK-3781, TASK-3772, TASK-3780 and TASK-3870), not of this task. TASK-3870 changes no firmware code, only the version text, so its own part of the image was not measured. Its cost is in the file system: v2.js is 1816 B larger after gzip (238591 to 240407 B, measured with gzip -9 on the two commits) and the four language files are 43 B larger together.

Not tested: a real gateway that registers, and the real registration server. On two units with beta.1017 a hidden tab asked for no settings in 5 minutes; registration was off there.
<!-- SECTION:NOTES:END -->
