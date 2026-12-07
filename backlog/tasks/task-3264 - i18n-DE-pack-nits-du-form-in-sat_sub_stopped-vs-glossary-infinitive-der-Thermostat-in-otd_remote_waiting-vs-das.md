---
id: TASK-3264
title: >-
  i18n DE pack nits: du-form in sat_sub_stopped vs glossary infinitive, 'der
  Thermostat' in otd_remote_waiting vs 'das'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T14:04:00Z'
updated_date: '2026-12-07T00:29:56Z'
labels:
  - webui
  - i18n
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1245000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in the TASK-3047 review. (1) de.json tools.sat_sub_stopped and tools.sat_sub_stopped_takeover use the du-imperative 'Prüfe'; glossary lines 210-214 prefer the infinitive ('Verbindung prüfen'), change both keys together. (2) de.json otd_remote_waiting says 'der Thermostat'; the rest of the pack says 'das Thermostat'. Web UI only, DE pack only, no urgency.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 DE pack: tools.sat_sub_stopped and tools.sat_sub_stopped_takeover use the infinitive (glossary), otd_remote_waiting says 'das Thermostat'; i18n tests green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-07 otgw-webui: i18n/de.json only. sat_sub_stopped 'Verbindung prüfen und SAT dann aus- und wieder einschalten, um es neu zu starten.', sat_sub_stopped_takeover 'Verbindung prüfen.' (infinitive, glossary Deutsch section: no du/Sie, instructions as infinitive), otd_remote_waiting 'wartet, bis das Thermostat den Wert liest' (the other 9 uses in the pack say das/dem Thermostat). No test pins these strings (git grep over tests/src/i18n). Evidence: de.json parses; i18n-lang 6/6, i18n-no-hardcoded 3/3, i18n-telemetry-consent-sync 10/10, i18n-el-review-3047 4/4, one file per call. No red run: there is no test that asserts grammar. Not verified: by a native speaker.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
German SAT stopped texts and otd_remote_waiting in the infinitive/neutral form as agreed (i18n/de.json). Evidence: i18n tests lang 6/6, no-hardcoded 3/3, consent-sync 10/10 on the rebased tip. Pushed in 6f3f20e38 (beta.562). Not verified: native-speaker read of the German wording.
<!-- SECTION:FINAL_SUMMARY:END -->
