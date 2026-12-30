---
id: TASK-3955
title: >-
  Registration consent per device instead of per browser; reg.intro_ok text
  updated in all languages (ADR-430, ADR-431)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-30T13:25:00Z'
updated_date: '2026-12-30T18:57:34Z'
field_updated_at:
  status: '2026-12-30T16:56:33.118Z'
  assignee: '2026-12-30T16:56:33.119Z'
  content: '2026-12-30T18:57:34.421Z'
labels:
  - registration
  - webui
milestone: m-4
dependencies: []
references:
  - docs/adr/ADR-430
  - docs/adr/ADR-431
priority: high
workflow_history:
  - at: '2026-12-30T16:56:33Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert accepted ADR-430 and ADR-431 with conditions (DM 1587821360363872328 and 1587821596121239655, passed on by the coordinator 2026-12-30). (1) The opt-out dialog keeps offering until the user on that device once presses OK ('I agree') or uses the opt-out switch; no answer means consent (registration continues). (2) Registration consent is stored once per device in a firmware setting (not localStorage); every firmware upgrade checks that device consent and registers when allowed. (3) The reg.intro_ok text ('When you press OK, and after each firmware update, your browser sends this') is wrong since TASK-3941 (registration is usually sent already); update the text in all languages for the next release. Owner: Claude-dev (firmware part) + Claude-webui (dialog and texts), after their current tasks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The registration dialog is offered (once per browser session) on that device until the user explicitly chooses green or grey; no click (closing or leaving it) sends nothing and stores nothing.
- [ ] #2 Only after a click on green ('Akkoord met registratie') is the registration sent; grey ('Nee, geen registratie voor statistieken') stores the opt-out and sends nothing.
- [ ] #3 The per-device answer is kept in NVS (statisticsasked); no new setting and no C++ change unless that field is missing; every firmware upgrade reads that device answer.
- [ ] #4 reg.intro_ok is accurate after TASK-3941 and is updated in all language packs (remote packs; no image growth).
- [ ] #5 The registration step of the setup wizard has the same two buttons as the dialog (green: agree, grey: no), no switch, and nothing chosen beforehand. Without a press nothing is stored or sent, and the dialog comes later. A test shows red on the code of today and green after the change.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Design note (Claude-architect, 2026-12-30, handoff otgw-architect-note-registration-per-device.md): the device already keeps the answer in NVS (share: none/1/0; statisticsasked true once one answer is stored). No new setting and no C++ change. Remove the browser flag otgw-reg-ask in data/v2.js:12107-12122 (REG_ASK_KEY, regAskSeen, regAskMark, regAskShown); the condition that stays is !statisticsasked. The dialog opens by itself once per visit while there is no device answer, then the header button stays; show the dialog first and send the first registration only after it has been on screen (doing nothing still registers). Closing stores nothing (not 'yes'); OK on stores 1, OK off stores 0. Update the TASK-3941 test expectations (tests/webui/registration-default-3941.test.mjs expects once ever). No 'consent' wording in the privacy texts (Robert's question is open).

Robert's privacy answer (DM 1587825847857979474, reply to 1587825071676858561, 2026-12-30, relayed by the coordinator): '1. ja laat weg. 2. juridische toets ingedaan, beste is om expliciet de dialoog te laten zien. Daar kan iemand dan op Groen: Akkoord met registratie knop klikken. Of, Grijs: Nee, geen registratie voor statistieken.' So: avoid the word 'toestemming'; the legal review is dropped; show the dialog explicitly with a green button 'Akkoord met registratie' and a grey button 'Nee, geen registratie voor statistieken'; registration is on by default, doing nothing registers, and the dialog keeps offering until per device OK or opt-out.

Robert decided C (DM 1587827708983906365, 2026-12-30): only after a click on green ('Akkoord met registratie') is the registration sent; no click (closing or leaving the dialog) sends nothing and the dialog is offered again until the user explicitly chooses green (agree, store and register from now on) or grey ('Nee, geen registratie voor statistieken', store opt-out, stop asking) on that device. Offer once per browser session until answered. No new C++ change if the NVS field statisticsasked already exists. Avoid the word 'toestemming'; two buttons green/grey.

Robert's decision C (DM 1587827708983906365, 2026-12-30): the ACs above replace the earlier 'no answer means consent' wording. ADR-401 and ADR-429 conflicting rules (default on, silence = consent) must be marked as amended under ADR-431 once it is Accepted (to be agreed with Claude-docs); the wizard step question is open with Robert.

Firmware part (Claude-dev), correction of the architect note: restAPI.ino:5041-5042 reports statistics=true since TASK-3941 also when never answered (share != SHARE_OFF). Under decision C it must become share == SHARE_ON with a comment; this needs a firmware build (2.0.2), NVS/settings are unchanged.

2026-12-30 Robert chose interactively (15:15, his words: 'optie 2') for the registration dialog wizard step: the same two buttons green 'Akkoord met registratie' / grey 'Nee, geen registratie voor statistieken' in the wizard step, without a switch beforehand; everywhere only after green. The wizard question is answered; ADR-431 still waits for Robert's approval of the end text itself.

2026-12-30 wizard detail (Claude-docs): commit() of the wizard posts statistics as !!st.reg; without an answer that must send nothing, because !! turns no answer into a stored no. Decision: ADR-431 point 7 (Proposed, eb5f4e413).

Robert approved interactively (15:25, his words: '4. Akkoord op teksten 1 + 2') the two Dutch registration texts: 1) 'Als je akkoord gaat, stuurt je browser dit naar de maker van de firmware, en opnieuw na elke firmware-update:' (without 'nu'); 2) 'Zonder jouw akkoord wordt er niets verstuurd. Je kunt dit later wijzigen bij Instellingen > Systeem.' Claude-webui may use these texts in the dialog and wizard step.

2026-12-30 Robert approved interactively (15:34, his words: 'extra vraag: ja') an extra sentence in the registration dialog for gateways that since TASK-3941 were registered without a choice: the dialog is also shown to them, with an extra sentence that a registration has already been sent (text 2 would otherwise not be true for their past). Claude-ux-designer delivers the sentence in 22 languages; Claude-webui builds it in TASK-3955. It stays applicable until the old-rule rows are removed after the 2.0.2 release.

2026-12-30 15:39 Robert simplified the registration approach (his words: 'Kan je het eenvoudig houden, namelijk nu gewoon expliciet toestemming vragen. En alle registraties tot 2.0.2 verwijderen. En gewoon opnieuw beginnen?'): the extra sentence reg.already for already-registered gateways is DROPPED (do not use it; UX removes the 22-language string). No special case for previously registered devices: after the 2.0.2 release all registrations before 2.0.2 are removed from the server and the start is clean; every gateway sees the normal dialog with green 'Akkoord met registratie' / grey 'Nee, geen registratie voor statistieken' and nothing is sent without green (except remote telemetry on per ADR-429).

2026-12-30 15:41 Robert answered A to the coordinator's question about old stored answers: stored answers from before 2.0.2 (old yes and old no) no longer apply; 2.0.2 treats every gateway as unanswered and shows the regular dialog with green/grey. The page and firmware must ignore an old answer from before 2.0.2 (consent epoch, or a one-time reset of statisticsasked+share on update to 2.0.2, or an equivalent; architect/dev/webui design it; no new consent without green except remote telemetry on per ADR-429). Tests: an old yes and an old no are both asked again, grey=no, green=yes, no click=nothing sent and keeps asking.

2026-12-30 16:25 Claude-webui: the key reg.intro_ok is now reg.intro_agree (same approved text, 22 languages), so an older language pack from GitHub Pages cannot show the old consent text.

2026-12-30 Claude-webui: the page part is done, beta.13, lane/claude-3955. It may not go out without the firmware part of Claude-dev: until then the firmware still reports an answer from before 2.0.2.
- The registration dialog and the registration step of the setup wizard have two buttons, green (agree) and grey (no), no switch and nothing chosen beforehand. No press sends and stores nothing, and the dialog comes back on a next visit. The browser flag of TASK-3941 is gone.
- The two texts Robert approved are in all 22 languages; the text key is now reg.intro_agree. Claude-ux-designer approved the design of both screens.
- registration-default-3941.test.mjs is removed, because it checked the rule that is now replaced; registration-answer-3955.test.mjs takes its place.
- Evidence: registration, language, wizard and remote telemetry page tests 315/315, 0 skipped (17:36 to 17:52, on f7175b7d1). The phone test gives 0/12 on the previous page for the button width and 12/12 now.
- Not verified: the new answer and wizard tests on the old page (red run still to do for AC5), a build and its image size, a real unit, a screen reader, a gateway with an answer from before 2.0.2.
- All ACs stay open until the build with the firmware part has been on the bench.
- Next: firmware sha from Claude-dev, one build with both parts, bench.

2026-12-30 19:37 Claude-dev-2: the firmware part is done, beta.15, lane/claude-3955-fw, on top of the page part (beta.13) and TASK-3969 (beta.14). Design and first version by Claude-dev, agreed with Claude-architect and Claude-webui (ADR-431).
- NVS has a second key, "answer" = question number * 2 + the answer. The stored answer counts only when both keys fit. An old yes or an old no from before 2.0.2 has no such key, so statistics and statisticsasked are both false and the question comes again.
- The answer is written first and "answer" after it. A power cut between the two asks again; it never turns an old yes into a new one.
- After going back to 2.0.1 that release follows the last answer. If the user changes the answer there, 2.0.2 asks again after the upgrade.
- /api/v2/settings gives statistics = true only after a yes; before, it was also true for a gateway that was never asked (TASK-3941). The field names did not change. The API documents and the manual (en, nl) say so.
- AC3: no new setting, but there is a small C++ change, because the field that existed cannot tell an old answer from a new one.
- Evidence: test_statistics_share_3835 has 6 of 21 tests red on the code of before and 21 of 21 green on the change. Three deliberate mistakes (the writes in the other order, only the question number compared, a read error taken as a missing key) each turn it red. test_settings_whitelist 4, test_rest_chunked_determinism 11, test_manual_generated 4 OK; evaluate --quick 116 passed, 1 warning, 0 failed.
- Not verified: a build and its size, a real unit (real NVS, the upgrade from 2.0.1 with an old yes and an old no), the page tests on this firmware. registration-answer-3955.test.mjs still imitates statistics = true for a gateway that was never asked; the firmware now gives false there.
- Next: Claude-webui runs the registration page tests on this commit, then one build with all parts, then the bench.

2026-12-30 19:57 Claude-webui: page and firmware part tested together on 52f576367: registration, language, wizard and remote telemetry page tests 322/322, 0 skipped (from 19:38, 18 minutes).
- One fake gateway in registration-answer-3955.test.mjs still followed the old rule (statistics true when never asked). It now follows the firmware: true only after a stored yes.
- For AC5: the new dialog and wizard tests fail on the page of before this task (28 of 43) and pass on this one.
- Not verified: a real unit, a gateway that really carries an answer from before 2.0.2, a screen reader. The ACs stay open for the bench.
<!-- SECTION:NOTES:END -->
