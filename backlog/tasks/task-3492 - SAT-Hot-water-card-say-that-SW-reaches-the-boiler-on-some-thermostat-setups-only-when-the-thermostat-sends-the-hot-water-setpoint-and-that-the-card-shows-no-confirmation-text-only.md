---
id: TASK-3492
title: >-
  SAT Hot water card: say that SW= reaches the boiler on some thermostat setups
  only when the thermostat sends the hot water setpoint, and that the card shows
  no confirmation (text only)
status: To Do
assignee: []
created_date: '2026-12-17T00:22:54Z'
updated_date: '2026-12-22T12:05:15Z'
labels:
  - webui
  - i18n
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1399000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Text only, no behaviour change; for otgw-webui. The SAT card Hot water says 'SAT sends this setpoint to the boiler only while standalone DHW control is on' (v2.js:701, v2.html:416, docs MANUAL.md:540 and docs/manuals/en/ch03-web-interface.md:57). That is true for SAT, but on OT-Direct in gateway mode with a thermostat connected the SW= it sends reaches the boiler only through the thermostat's own ID56 frames or an alternative slot, and the card shows no confirmation (code facts and file:line in TASK-3490, note of 2026-12-17; field case: a Honeywell T87M2018 on a Nefit NXT HRC 24/CW4, two captures with 0 SW= lines and 0 ID56 frames). Decided by the architect under Robert's delegation (2026-12-16 22:33, relayed by the coordinator 2026-12-17): 2.0.0 gets this text, the behaviour fix is TASK-3490 in 2.1.0. Proposed English wording of the new sentence pair, shown under the existing hint: 'On some setups with a thermostat, the boiler only takes this setpoint when the thermostat itself sends the hot water setpoint. This card does not show whether the boiler accepted it.' Use a new key h_mon.sat_dhw_ot_note so that the existing parity test (tests/webui/i18n-lang.test.mjs) proves the text exists in every pack; the first sentence of the old hint stays as it is.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 English text in the v2.js English bundle under a new key h_mon.sat_dhw_ot_note, exactly: 'On some setups with a thermostat, the boiler only takes this setpoint when the thermostat itself sends the hot water setpoint. This card does not show whether the boiler accepted it.'; v2.html shows it under the existing hint in the Hot water card (id satDhwNote, class sat-hint); no other markup or behaviour changes
- [ ] #2 Translations in i18n/de.json, i18n/nl.json and i18n/el.json through the translate_webui_otgw-firmware skill (glossary i18n/glossary.md, two adversarial reviews and the editor pass), same placeholders (none), no em or en dashes in any pack text
- [ ] #3 One new host test file in tests/webui (run alone, never with other webui tests): the key exists in the English bundle and in every i18n pack with a non-empty text that differs from English in de, nl and el, and v2.html carries data-i18n="h_mon.sat_dhw_ot_note" in the Hot water card; red before the change and green after; the existing i18n-lang test stays green
- [ ] #4 Screenshot of the Hot water card in English and one pack with synthetic data, taken in the Chrome slot rules of the machine (CPU and commit charge read first), attached to the task evidence
- [ ] #5 Docs: the sentence about standalone DHW control in docs/MANUAL.md:540 and docs/manuals/en/ch03-web-interface.md:57 gets the same caveat (setpoint reaches the boiler on some setups with a thermostat only when the thermostat sends the hot water setpoint; no confirmation on the card); python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
