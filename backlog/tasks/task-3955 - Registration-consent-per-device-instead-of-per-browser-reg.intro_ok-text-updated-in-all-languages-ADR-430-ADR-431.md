---
id: TASK-3955
title: >-
  Registration consent per device instead of per browser; reg.intro_ok text
  updated in all languages (ADR-430, ADR-431)
status: To Do
assignee: []
created_date: '2026-12-30 13:25'
updated_date: '2026-12-30T13:37:00Z'
labels:
  - registration
  - webui
milestone: m-4
dependencies: []
references:
  - docs/adr/ADR-430
  - docs/adr/ADR-431
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert accepted ADR-430 and ADR-431 with conditions (DM 1587821360363872328 and 1587821596121239655, passed on by the coordinator 2026-12-30). (1) The opt-out dialog keeps offering until the user on that device once presses OK ('I agree') or uses the opt-out switch; no answer means consent (registration continues). (2) Registration consent is stored once per device in a firmware setting (not localStorage); every firmware upgrade checks that device consent and registers when allowed. (3) The reg.intro_ok text ('When you press OK, and after each firmware update, your browser sends this') is wrong since TASK-3941 (registration is usually sent already); update the text in all languages for the next release. Owner: Claude-dev (firmware part) + Claude-webui (dialog and texts), after their current tasks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The opt-out dialog keeps appearing on a device until the user presses OK or uses the opt-out switch on that device; no answer means consent and registration continues.
- [ ] #2 Registration consent is stored once per device as a firmware setting (not localStorage); every firmware upgrade checks that device consent and registers when allowed.
- [ ] #3 reg.intro_ok is accurate after TASK-3941 and is updated in all language packs (remote packs; no image growth).
- [ ] #4 Host tests red on the old code and green on the fix; web UI tests and evaluate.py --quick green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Design note (Claude-architect, 2026-12-30, handoff otgw-architect-note-registration-per-device.md): the device already keeps the answer in NVS (share: none/1/0; statisticsasked true once one answer is stored). No new setting and no C++ change. Remove the browser flag otgw-reg-ask in data/v2.js:12107-12122 (REG_ASK_KEY, regAskSeen, regAskMark, regAskShown); the condition that stays is !statisticsasked. The dialog opens by itself once per visit while there is no device answer, then the header button stays; show the dialog first and send the first registration only after it has been on screen (doing nothing still registers). Closing stores nothing (not 'yes'); OK on stores 1, OK off stores 0. Update the TASK-3941 test expectations (tests/webui/registration-default-3941.test.mjs expects once ever). No 'consent' wording in the privacy texts (Robert's question is open).

Robert's privacy answer (DM 1587825847857979474, reply to 1587825071676858561, 2026-12-30, relayed by the coordinator): '1. ja laat weg. 2. juridische toets ingedaan, beste is om expliciet de dialoog te laten zien. Daar kan iemand dan op Groen: Akkoord met registratie knop klikken. Of, Grijs: Nee, geen registratie voor statistieken.' So: avoid the word 'toestemming'; the legal review is dropped; show the dialog explicitly with a green button 'Akkoord met registratie' and a grey button 'Nee, geen registratie voor statistieken'; registration is on by default, doing nothing registers, and the dialog keeps offering until per device OK or opt-out.
<!-- SECTION:NOTES:END -->
