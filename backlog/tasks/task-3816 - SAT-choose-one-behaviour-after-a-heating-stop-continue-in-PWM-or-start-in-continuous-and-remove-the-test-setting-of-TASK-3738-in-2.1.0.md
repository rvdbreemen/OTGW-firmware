---
id: TASK-3816
title: >-
  SAT: choose one behaviour after a heating stop (continue in PWM or start in
  continuous) and remove the test setting of TASK-3738, in 2.1.0
status: To Do
assignee: []
created_date: '2026-12-24T11:53:12Z'
updated_date: '2026-12-24T18:03:34Z'
field_updated_at:
  content: '2026-12-24T18:03:34.916Z'
labels:
  - sat
milestone: 2.1.0
dependencies:
  - TASK-3738
priority: medium
ordinal: 3772000
workflow_history:
  - at: '2026-12-24T11:53:14Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3738 adds the test setting "After a heating stop". In 2.1.0 Robert chooses one of the two, on the recordings that exist by then, and the setting goes. Robert, interactive in the coordinator session, 12:33 on 2026-12-24: "Ja, vóór 2.0.0 stable", for the question whether a follow-up task chooses one of the two behaviours and removes the setting, and for which version.

Changed on 2026-12-24: Robert, interactive in the SAT session at 17:39 or shortly before, on a question that named the earlier answer "Ja, vóór 2.0.0 stable" and a later "Ja, 2.1.0 (Recommended)" in the SAT session: "2.1.0 (Recommended)". So 2.0.0 comes out with the test setting of TASK-3738 in it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A comparison of both settings, from recordings of the same boiler where they exist, is shown to Robert: number of starts, burn length and room temperature, with what the data does not show
- [ ] #2 Robert's choice is quoted in the notes with its time or message id
- [ ] #3 The setting is gone from the web page, REST, MQTT and the settings file; a settings file that still has the key loads without an error and gives the chosen behaviour (test red before, green after)
- [ ] #4 The manual and the release notes name the behaviour that stays
<!-- AC:END -->
