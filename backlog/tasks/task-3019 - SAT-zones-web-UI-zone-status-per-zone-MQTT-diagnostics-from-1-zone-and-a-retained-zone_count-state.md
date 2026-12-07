---
id: TASK-3019
title: >-
  SAT zones: web UI zone status, per-zone MQTT diagnostics from 1 zone, and a
  retained zone_count state
status: Done
assignee:
  - '@claude'
created_date: '2026-11-21T17:16:00Z'
updated_date: '2026-12-07T09:46:26Z'
labels:
  - sat
  - mqtt
  - webui
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1134000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
gruijter, #alpha-testing msg 1573748508622721095 (2026-11-21), three requests: (1) the web UI shows no zone status; add temperature, target and active per zone. (2) sat/zone/<n>/active|output|error are only published when zone_count > 1, so a single zone cannot be checked; publish them from 1 zone. Verified at origin/dev: satPublishZoneDiagnostics() is called only under 'if (settings.sat.iZoneCount > 1)' (SATcontrol.ino:8330; also :6602). (3) zone_count has a set command (MQTTstuff.ino:775, SATzonecount) but no retained state topic, so clients cannot read it back. Tester request: needs Robert's OK. Fits the TASK-3014 naming work (areas vs zones).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert decides which of the three go in
- [x] #2 Per the decision: zone diagnostics publish from zone_count >= 1; zone_count state topic (retained or heartbeat per ADR-111); web UI zone status rows; host test on the real publisher red before / green after; screenshots for the UI
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN (otgw-webui, 2026-11-26; nothing built). Decided by Robert 2026-11-21 (msg 1573770202410123305) and entry 459: zone_count counts EXTRA rooms only, default 0, zone diagnostics from 1 zone, zone_count state topic, web UI zone status. Reading the code first changes the migration question:
FINDINGS (origin/dev 9f3b8af60): the zone loops already count extra rooms. satControlLoop SATcontrol.ino:8214-8225 runs for z < iZoneCount over satZones[0..]; satPublishZoneDiagnostics :3726-3735 and satShouldDiscoverZone :3510-3514 likewise; a zone without usable inputs counts as no zone (comment :8209-8210). So stored zone_count=1 behaves today as 'one extra room, silent if it gets no data'. Only the comment SATtypes.h:613 ('1 = single-zone'), the default 1, the clamp 1..4 (settingStuff.ino:1251) and the diagnostics gate '> 1' (:8330, deliberate TASK-1440) carry the old 'main room only' meaning. No code path treats 1 as main-room-only, so NO value mapping is needed for behaviour: stored 0 stays 0 once the clamp allows it, stored 1 keeps meaning one extra room.
Proposed migration rule (for otgw-dev's sub-task): (a) default 0, clamp 0..4 in settingStuff + REST range + settings help; comment SATtypes.h fixed; (b) stored values untouched; (c) to keep untouched installs (stored default 1, no zone data) free of new retained traffic (the TASK-1440 concern), publish zone/<n>/active|output|error only for zones that have ever received data (satZones[i].iLastUpdateMs != 0) or are explicitly counted AND have data; gruijter's single zone with pushed data then publishes from 1 zone; (d) new retained sat/zone_count state through publishIfChangedI (ADR-111) with the shadow in the republish reset. Open point for otgw-dev to confirm: an install that set 1 deliberately and pushes nothing stays silent under (c), same as today.
SPLIT: firmware sub-task (otgw-dev): a-d above plus a 'zones' array in /api/v2/sat/status (index, room_temp, setpoint, active, per zone up to iZoneCount; satSendStatusJSON SATcontrol.ino:4921 region) with a host test on the real code, red old / green fix. Web UI (me, after the status field lands): zone status rows per zone (temperature, target, active) in the SAT status view, hidden at 0 zones, EN/NL/DE/EL labels (nl 'Zone 1', no 'area' wording per TASK-3014), a webui test red/green, screenshots before/after light+dark, help text if a row needs one. Docs: manual ch05 5.15 / h05, MQTT.md zone_count state row: otgw-docs or me with a docs slot.
Not verified yet: everything above is plan only.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-21 gruijter follow-up (msg 1573750283282940076): the docs say every zone, zone 1 included, is an extra room next to the main room, yet iZoneCount defaults to 1 (SATtypes.h:614 comment: '1-4, default 1 = single-zone') and diagnostics need > 1, which looks like a leftover of '1 = main room only'. Suggests default zone_count 0 (no extra rooms) and zone topics from 1 zone. Verified: the code comment and the docs disagree on what zone_count = 1 means; the design must settle the meaning first (and migrate stored 1s accordingly).

2026-11-21: released by Robert in #alpha-testing (msg 1573770202410123305, reply to our zone_count note): fix as suggested, i.e. gruijter's suggestion: zone_count counts extra rooms only (default 0 = no extra rooms, matching the docs), zone diagnostics publish from 1 zone, plus the zone_count state topic and web UI zone status of the first note. Migration of stored zone_count = 1 (old meaning 'main room only') is for the plan to state.

2026-11-21: Robert confirmed the zone_count meaning (DM check answered A) and timing after Wednesday 25 Nov; recorded as entry 459 in the private SAT decision register. Open per entry 459: exact migration mapping of stored values (check how the code counts the main room first).

2026-11-26 otgw-webui: AC1 already decided: Robert 2026-11-21 (msg 1573770202410123305) took all three requests, zone_count meaning confirmed by DM (entry 459). Open for the plan: migration mapping of stored zone_count (1 = main room only under the old meaning) after reading how the code counts the main room; timing after 25 Nov.

otgw-architect verification 2026-11-27 21:xx (D-class triage): kept. Firmware side is in TASK-3102 (b56c4a143: zone topics from one extra room, retained sat/zone_count). OPEN in AC2: web UI zone status rows and the screenshots (owner otgw-webui), and a host test red/green named for this task.

2026-12-07 otgw-webui: web UI part done in lane wt-ba-3019 (from origin/dev 0b5eaddd1; firmware part is TASK-3102 b56c4a143, zones[] in sat/status SATcontrol.ino:4737). Change: SAT page Technical view gets a card 'Extra rooms (zones)' (v2.html satZonesCard, v2.js satRenderZones) with one row per zones[] entry: 'Zone n' = '<room> °C, target <setpoint> °C, active|inactive', 'waiting for data' while room_temp and setpoint are null; the card is hidden when zones[] is empty or missing (older firmware). EN in I18N_EN, nl, de, el added (Greek draft). New tests/webui/sat-zones-status-3019.test.mjs 4/4 green; on origin/dev data (OTGW_DATA_DIR) 1 pass 3 fail (the no-card case passes by design, the three zone cases fail). i18n-lang 6/6, i18n-no-hardcoded 3/3, sat-settings-i18n-3284 4/4, i18n-followups 4/4 (one file at a time); evaluate --quick 104/0. Synthetic screenshots: OTGW-field-data/_comms/shots-3019/zones-1400.png and zones-375-nl.png (viewed 375 nl: card between External sensors and Simulation, no overflow). NOT verified: on a real unit with extra rooms (needs a build + bench run), the 3 requested MQTT items are firmware (TASK-3102).

2026-12-07 10:47 otgw-webui: bench PASS from the bench-tester on .76, build 2.0.0-beta.575+4a1abd8 (OTA, githash confirmed), n=1. I read the evidence myself (OTGW-field-data/bench-76/2026-12-07_575_4a1abd8/ui, json + png; ledger _builds/2.0.0-beta.575+4a1abd8.md): A) satzonecount 1 without data: card between Smart features and Simulation & diagnostics, row 'Zone 1 - target - waiting for data', REST zones [{1,null,null,false}]; B) synthetic zone data via MQTT: 'Zone 1 20.5 C, target 21.0 C, active', REST agrees (png viewed: card renders in line with its neighbours); NL title 'Extra ruimtes (zones)'; C) satzonecount 0: REST zones [] and card display none; no page exceptions; settings diff empty after restore.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Final Summary (otgw-webui, 2026-12-07). AC1 was decided earlier (Robert 2026-11-21, msg 1573770202410123305, entry 459). AC2 per the decision: zone diagnostics from zone_count >= 1, retained sat/zone_count state, zones[] in sat/status = firmware TASK-3102 (Done; its AC6 bench check is the bench-tester's and is not part of this task). This task: web UI zone status rows. Change: SAT page Technical view, card 'Extra rooms (zones)' (v2.html satZonesCard, v2.js satRenderZones), one row per zones[] entry (room, target, active|inactive, 'waiting for data' while null), hidden when zones[] is empty or missing; EN, nl, de, el. Evidence: tests/webui/sat-zones-status-3019.test.mjs 4/4 green, on origin/dev data 1 pass 3 fail (the no-card case passes by design, the three zone cases fail); i18n-lang 6/6, i18n-no-hardcoded 3/3, sat-settings-i18n-3284 4/4, i18n-followups 4/4; evaluate --quick 104/0; synthetic screenshots OTGW-field-data/_comms/shots-3019/; build esp32-combo 2.0.0-beta.575+4a1abd8 SUCCESS; bench PASS on .76 (see the 10:47 note). NOT verified: more than one zone, the 'inactive' state on a real unit (a zone turns inactive after the 300 s sensor timeout; covered only by the headless test), 375 px on a device (headless test only: no horizontal scroll, screenshot viewed), the Dutch, German and Greek wording by a native reader (Greek is a draft), a soak.
<!-- SECTION:FINAL_SUMMARY:END -->
