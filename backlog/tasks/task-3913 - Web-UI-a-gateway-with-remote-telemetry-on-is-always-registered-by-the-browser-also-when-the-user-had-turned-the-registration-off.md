---
id: TASK-3913
title: >-
  Web UI: a gateway with remote telemetry on is always registered, by the
  browser, also when the user had turned the registration off
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-12-27T10:02:07Z'
updated_date: '2026-12-28T19:04:07Z'
field_updated_at:
  status: '2026-12-28T19:04:07.726Z'
  assignee: '2026-12-27T10:02:26.816Z'
  content: '2026-12-28T19:04:07.726Z'
labels:
  - webui
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3869000
workflow_history:
  - at: '2026-12-27T10:02:15Z'
    status: To Do
  - at: '2026-12-27T10:02:26Z'
    from: To Do
    status: In Progress
  - at: '2026-12-28T19:04:07Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today the registration and remote telemetry are two switches that never change each other (ADR-401, point 4), and a gateway in use registers only after the user answers the card. So a gateway can send recordings without a registration. Web files only, by otgw-webui, as beta.1031. It needs ADR-429, which amends ADR-401.

Robert, interactive in the coordinator session, 2026-12-27, answer received 10:39. To the question how to get "register first, then remote telemetry" he chose none of the options and typed: "Nee, de Younes moet altijd via de browser registreren, ongeacht wat er vervolgens met Remote wordt ingesteld dus registratie gaat via de browser Remote deletie. Als dat aangezet wordt dan doet de fee nog wat registratie en uploaden van data." (dictated; "Younes" is read as "units" and "Remote deletie" as "remote telemetry"). So the gateway never registers by itself. To the question what happens when somebody turns the registration off but wants remote telemetry: "Telemetry aan = registreren (Recommended)".

Robert, interactive in the coordinator session, 2026-12-27, 10:54, on a gateway that had telemetry on already and is never opened in a browser after the upgrade: "Doorgaan, registratie bij bezoek (Recommended)". The upload goes on; the registration follows when somebody opens the page.

Robert, interactive in the coordinator session, 2026-12-27, 10:58, on when: "In RC5 (Recommended)".

Robert, interactive in the coordinator session, 2026-12-27, 11:05:

- Telemetry is on, but the user turned the registration off on purpose: "Toch registreren". The option said that this goes against an earlier no.

- The registration is turned off later while telemetry is on: "Nee, upload blijft".

- A gateway that had telemetry on registers without a button, with the rounded location and the board details, which ADR-401 forbids today: "Automatisch, zoals besproken". The option said that this goes into ADR-429 and the release notes.

Robert, interactive in the coordinator session, 2026-12-27, 11:12, to the question whether the page registers such a gateway again at a later visit after somebody turned the registration off: "Ja, telkens weer". The option said that the registration switch then has no effect and must be hidden or locked.

What this changes in ADR-401: point 1 (nothing is sent before the user has seen the step or the card), point 4 (the two switches never change each other), and the rules "Send nothing before the user has pressed the button of the step or the card" and "off stays off", all for a gateway with remote telemetry on. For a gateway with telemetry off ADR-401 stays as it is.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Turning remote telemetry on in the web page, in the wizard and in Settings, also turns the registration on and sends it before telemetry is turned on; the text at the switch says so before the user chooses
- [x] #2 A gateway that has remote telemetry on registers by itself at the next visit to the page, also when the registration was never answered or was turned off; until then its upload goes on
- [x] #3 While remote telemetry is on, the registration switch is hidden or locked, and the page says why and that turning remote telemetry off gives the choice back
- [x] #4 The gateway never sends the registration itself; only the browser does
- [x] #5 A gateway with remote telemetry off keeps its own choice for the registration, and off stays off
- [x] #6 No text still says the opposite: that the registration is separate from remote telemetry, that off means that nothing is sent, or that turning the registration off is enough before asking for removal. This covers the page in all five languages, the manual (en, nl) and the remote telemetry guide
- [x] #7 ADR-429 amends ADR-401 and names all the changes in the description, with the words of Robert; he accepts it before the code is on dev
- [x] #8 The release notes say that a gateway with remote telemetry on is registered without a question, also after an earlier no, what is sent, and how to stop it
- [x] #9 When the server does not answer, the page says what happened with both choices, and the retries of ADR-415 still work
- [x] #10 Browser tests are red on the old page and green on the new one for the first, second, third and fifth criterion; python evaluate.py --quick shows no new FAIL
- [x] #11 After such an automatic registration the page shows a message once: what was sent, and how to stop it (turn remote telemetry off). No question and no click before it is sent. ADR-429 says this too
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-27, 11:16, to the proposal of one message afterwards: "Ja, éénmalig melden (Recommended)". The option said: what was sent and how to stop it, no question, no click before. This is criterion 11.

otgw-webui, 2026-12-27: built, page only (no firmware code). A Yes to remote telemetry sends the registration first and then turns telemetry on; it waits at most 12 s for the server. A gateway that already has telemetry on registers by itself at the next visit and shows one message until OK. ADR-429 is Proposed.

After the review by otgw-dev-2 three faults were repaired, each with a case that is red on the reviewed page: a refused Yes now sends a corrective registration (B3), a Yes on a gateway that was registered before sends the new answer (B4), and a second Yes during the first shares its request (B5).

Evidence, 12:04 to 12:21, headless Chrome with a fake gateway and a fake server: registration-telemetry-3913 13 of 13 (the count includes the suite); on the page of 01d12e2b5 9 of the then 11 red, on the reviewed page B3, B4 and B5 red. registration-ui-3835 30 of 30, registration-3835 30 of 30, i18n-telemetry-consent-sync 13 of 13, i18n-no-hardcoded 3 of 3, remote-telemetry-ui 11 of 11 and remote-telemetry-optin 17 of 17. The last two were red first (11:52 to 12:19): remote-telemetry-optin cuts single functions out of the page and missed the new ones, remote-telemetry-ui did not wait for the registration that now goes first. Both tests were changed, the page was not. evaluate.py --quick 114 passed, 0 failed.

Not verified: a real gateway, the real registration server, Firefox and Safari. The German, Italian and Greek texts were not read by a native speaker. Whether the rule fits privacy law was not assessed.

RC5 close-out 2026-12-28 (otgw-docs), evidence read back: #1 to #5, #9, #11 tests/webui/registration-telemetry-3913.test.mjs 13 of 13 (cases A1/A2/B1 to B5/C1/D1), registration-ui-3835 30 of 30, remote-telemetry-optin 17 of 17, i18n-telemetry-consent-sync 13 of 13, i18n-no-hardcoded 3 of 3 in the full round (_evidence/rc5b-full/result.txt 14:17:08, 15:11:03, 15:11:08, 15:11:17, 15:11:18); on the page of 01d12e2b5 9 of 11 red (notes). Bench beta.1044 .63: bench-63/1044/reg.out 12:01:40 to 12:02:32, registration by itself once, message once, null after reload, card disabled and locked "Always on while remote telemetry is on"; ledger 15:09 row "registration step 9". #4 page only (commit 66774f0f7, no firmware sender). #6 manual chapter 3 EN/NL lines 100-109 and docs/guides/remote-telemetry.md line 77 updated. #7 ADR-429 Accepted 2026-12-27 (docs/adr/ADR-429). #8 RC5 notes breaking change and CHANGELOG entry (TASK-3913, ADR-429). #10 evaluate.py --quick 114 passed 0 failed (notes) and full round 1001/1001.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A gateway with remote telemetry on is always registered by the browser (also after an earlier no or no answer), and a Yes to remote telemetry sends the registration first; while telemetry is on the registration switch is locked and one message shows what was sent and how to stop (turn telemetry off) (beta.1031, in RC5 v2.0.0-beta.1044). ADR-429 accepted 2026-12-27; page in five languages, manual chapter 3 EN/NL and remote-telemetry guide updated; browser tests 13 of 13 (red on the old page 9 of 11) plus 30 of 30, 17 of 17, 13 of 13, 3 of 3; bench beta.1044 .63 registration step 9 PASS (reg.out); evaluate.py --quick 114 passed 0 failed.
<!-- SECTION:FINAL_SUMMARY:END -->
