---
id: TASK-3342
title: >-
  Location onboarding step always in the general wizard, location before the
  telemetry consent dialog, opt-out only while telemetry is off (web UI;
  ADR-336)
status: In Progress
assignee:
  - '@otgw-webui'
created_date: '2026-12-09T23:12:09Z'
updated_date: '2026-12-10T22:30:51Z'
labels:
  - webui
  - remote-telemetry
milestone: 2.0.0
dependencies:
  - TASK-3341
references:
  - >-
    docs/adr/ADR-336-the-location-becomes-a-general-setting-asked-in-onboarding-and-required-for-remote-telemetry-with-unchanged-telemetry-wire-names-amends-adr-318-and-adr-299.md
priority: high
ordinal: 1302000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Web UI part of ADR-336 (Proposed). Robert 2026-12-09: the location is a general setting, always part of onboarding, independent of SAT, and required when remote telemetry is switched on (choice B1: 'Opt-out blijft, behalve met telemetrie'). Copy and the step design come first from otgw-ux-designer, before any code. Depends on the firmware task TASK-3341 for the new keys. Robert 2026-12-09 (CLI, relayed verbatim by the coordinator): 'Als de locatie van een unit aangepast wordt, moet dit altijd doorgegeven worden aan remote telemetry als dat aanstaat.'
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The copy and the step are designed by otgw-ux-designer first; the agreed copy is quoted in the task notes before the first code commit
- [ ] #2 A unit that runs telemetry without a location gets the location dialog at the next web UI visit, and telemetry keeps running meanwhile
- [ ] #3 The web UI posts locationlat/locationlon; the old keys returned by REST GET are in SET_HIDE_ROW, so no row shows twice; opt-out shows the location as not set
- [ ] #4 Every new string goes through the language packs; the web UI tests run one file at a time and are green; screenshots before and after at 375 px and on desktop with synthetic coordinates; python evaluate.py --quick shows no new FAIL
- [ ] #5 Bench by otgw-bench-tester: the wizard step, the telemetry switch-on order and the opt-out rule on a real unit; with telemetry on, a location set in the wizard shows in the device record within 120 s; ledger line
- [ ] #6 The general wizard always shows a location step (confirm or change), with SAT on or off; the location gets its own card in Settings category system (no new rail item), outside the SAT lock (satChangeLoc leaves SAT_LOCK_IDS); SAT Weather keeps its toggle and the Set up a source path and gets an Open in Settings pointer row through selectSettingsCat/consumeReveal; the card ships before the SAT page drops its Location row (ADR-336 Decision 4, otgw-ux-designer PROPOSAL.md section 13)
- [ ] #7 Switching remote telemetry on shows the location dialog before the ADR-299 consent dialog; without a location telemetry stays off and the consent dialog is not shown; cancelling the location dialog means 'not now' (no final ADR-299 No; architect's reading, open question to Robert in ADR-336, follow his answer); 'Do not use a location' is not offered while telemetry is on
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-10 otgw-architect: ADR-336 is Accepted (Robert, interactive 07:45 via the BlueFlame session, relayed by the coordinator). The open question of AC7 is answered: cancelling the location dialog on the way to switching telemetry on means "not now" (Robert, about 07:49: "A: Niet nu (Recommended)"): telemetry stays off, no final ADR-299 "No", and no extra web UI code (remotetelemetryasked is not written on cancel).

2026-12-10 13:17, from the coordinator, relaying otgw-ux-designer (copy file OTGW-field-data/ux-satnav-2026-12-09/COPY-location-ux.md, section 3.6 'A board without PSRAM' and section 5 point 8; Robert's rule of 2026-12-10, TASK-3369): on a board without PSRAM the location dialog, the saved message, the row hint and the Location card must contain NO text about telemetry. Omit loc.tel_title and the loc.tel footer, loc.saved_tel, loc.row_hint_set and loc.optout_tel_note; use the two new whole-string keys loc.card_desc_nopsram and loc.confirm_body_nopsram (EN, nl, de, el). The B1/B2/B3/C keys (loc.treq_*, rtel.loc_*, loc.tel_on_*) must never be reached without PSRAM. Use the health answer (rtel.psram, the same source as the Settings card) and show no telemetry text at all while it is not known yet. Test to write with the implementation: with psram false, no text of the dialog, the saved message, the row hint or the Location card contains 'telemetry'. Not urgent; it follows when this task is picked up.

Robert 2026-12-10, interactive 23:04: '3339 gating, 3338/3341/3342 niet'. This task is a Known issue for 2.0.0 stable, not a gate (class waivable, TASK-1740 plan table 2.4); it stays in the 2.0.0 milestone until Robert says otherwise.
<!-- SECTION:NOTES:END -->
