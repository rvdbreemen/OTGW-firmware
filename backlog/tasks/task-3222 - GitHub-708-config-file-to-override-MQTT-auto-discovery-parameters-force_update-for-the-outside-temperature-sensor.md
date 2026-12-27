---
id: TASK-3222
title: >-
  GitHub #708: config file to override MQTT auto discovery parameters
  (force_update for the outside temperature sensor)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-03T15:44:00Z'
updated_date: '2026-12-27T10:48:20Z'
field_updated_at:
  content: '2026-12-27T10:48:20.130Z'
labels:
  - github
milestone: 1.8.0
dependencies: []
ordinal: 1226000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
https://github.com/rvdbreemen/OTGW-firmware/issues/708 by MarkC1210. Feature request: an override file so single entities get extra discovery parameters, in particular force_update: true, because Home Assistant ignores an unchanged outside temperature and SAT then sees it as stale. Maintainer decision needed (scope, ADR-077 streaming discovery). Check first whether a plain force_update for the temperature sensors is enough, without a general override file.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 1.x: setting mqtthaforceupdate (default off) is saved, loaded, sent by GET /api/v2/settings and accepted on POST
- [x] #2 1.x: with the setting on, the HA discovery configs of Toutside (ID 27) and Tr (ID 24) carry force_update:true; with it off, or for other sensors, they do not
- [x] #3 1.x: host test red on v1.7.11 and green on the fix; build exit 0; evaluate.py --quick 0 failed
- [ ] #4 Bench (1.x unit, bench-tester): after turning the setting on, the retained config homeassistant/sensor/.../Toutside/config contains force_update:true and HA records an unchanged outside temperature every interval
- [x] #5 Reply on GitHub #708 after the 1.8.0 beta with the outcome and the setting name
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-18 (Claude, 1.x triage): no discovery row sets force_update on 1.x or dev. A general override file conflicts with ADR-146 and the ESP8266 heap margins; smallest option is a per-row forceUpdate flag for Toutside (and maybe Tr) behind a setting, default off; user workaround: own HA YAML mqtt sensor on the same stat_t with force_update: true. Maintainer decision stays open. See docs/reviews/2026-12-18-1x-github-issues-voorstellen.md.

Robert, interactive, 20:17 UTC 2026-12-18, answer to the five decision points of docs/reviews/2026-12-18-1x-github-issues-voorstellen.md: "5. Kleine update." Interpretation: the small option, a per-row forceUpdate flag for slow temperature sensors (Toutside, maybe Tr) behind a setting that defaults off; no general override file. Line and release not named; to confirm.

Robert, interactive, 20:26 UTC 2026-12-18: "Ik wil alles in 1.8.0". Decision: no 1.7.12/1.7.13 hotfix; this work ships in 1.8.0 (otgw-1.x.x is already 1.8.0-beta.1).

2026-12-18 1.x implementation (worktree OTGW-1.x.x, branch claude/1x-issues-triage): flag MQTT_HA_FLAG_FORCE_UPDATE (0x10, MQTTstuff.h) on the base rows of ID 24 and ID 27 in mqtt_configuratie.cpp; HaDiscoveryContext.forceUpdate set from settings.mqtt.bHaForceUpdate in buildDiscoveryContext(); composeSensorPayload() writes "force_update":true only when row flag and setting are both set. Setting MQTThaforceupdate in settingStuff.ino (write+parse; a field with mqtt in its name already restarts MQTT, which republishes discovery JIT), REST mqtthaforceupdate in sendDeviceSettings and knownSettings, label and description in data/index.js. Per-source rows (0x07, separate sources) are not flagged: small scope as decided.

Evidence AC1-3 (this session): tests/test_ha_force_update.py compiles the real mqtt_configuratie.cpp on the host and composes the payloads. Fix: 4 tests OK (Toutside/Tr on = force_update, off = none, Tboiler and per-source Toutside = none, JSON well-formed). v1.7.11 copy (OTGW_SRC_DIR): FAILED (failures=4), compose output without force_update for Toutside and Tr. ./build.sh --firmware --no-archive exit 0, Sketch uses 779148 bytes (74%), globals 53776 bytes; evaluate.py --quick Failed: 0, health 100%; all 8 tests/test_*.py OK. AC4 (bench) and AC5 (GitHub reply) open.

2026-12-18 status comment on GitHub #708 at Robert's request ("Update je ook de issues op GitHub."): fix in draft PR #729 for 1.8.0, bench pending; https://github.com/rvdbreemen/OTGW-firmware/issues/708#issuecomment-7852827794. The reply-after-beta AC stays open.

2026-12-19: shipped in v1.8.0-beta.1 (prerelease, https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.8.0-beta.1), tag at release commit 93a1c561 on otgw-1.x.x, published by workflow run 50464208711 (workflow_dispatch, Robert approved the call; the git tag push was refused by the session proxy). Release verified via the API: prerelease true, draft false, 10 assets. otgw-1.x.x moved to beta.2 (742f5b19). Not bench-tested before release; the bench AC stays open. Beta comment on GitHub: https://github.com/rvdbreemen/OTGW-firmware/issues/708#issuecomment-7863755136

AC5: the beta comment names the setting MQTThaforceupdate and the release link (issue 708 comment 7863755136).

Code landed b48603e57 on origin/otgw-1.x.x, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

Code landed b48603e57 on origin/otgw-1.x.x, only bench/field AC open, moved per Robert rule 17 Dec (coordinator approved 2026-12-19).

Waiver AC4 (Robert, interactive 09:37): "Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Bench test = Host test." for "Bench (1.x unit, bench-tester): after turning the setting on, the retained config homeassistant/sensor/.../Toutside/config contains force_update:true and HA records an unchanged outside temperature every interval"

2026-12-20 otgw-docs, close list row approved by the coordinator (relaying Robert, 2026-12-17 09:37 rule, applied on the coordinator order of 2026-12-20 (close list rows approved on the condition that red-on-old or the named test passing is confirmed per task)). Code is in v1.8.0-beta.1. AC1 to AC3 and AC5 ticked earlier; AC3 is the host test tests/test_ha_force_update.py on otgw-1.x.x, red on v1.7.11 and green on the fix, with the 1.x build exit 0 and evaluate.py --quick 0 failed (notes). Residual risk: no 1.x unit confirmed that HA records an unchanged outside temperature after the setting is on. Follow-up: none.

Back to In Review (2026-12-22, Robert's go in session 7f05495e: 'Ja'). Reason: the rule of 2026-12-22 for Done without a bench result needs a red/green test, a named public beta and a field signal that was read back. The test and the beta (v1.8.0-beta.1, 93a1c561) are there, the field signal is not.

Review 2026-12-22 (code reading and host tests, no hardware): the code answers GH #708. Host tests in WSL: 9 of 9 pass on 742f5b19a. Open: a reply of the reporter on GH #708.

GitHub #708 is closed now, on the decision of Robert, interactive in the coordinator session, 2026-12-27, 11:46: "Nu al bij beta/RC". That is before the stable release: the repair is in v1.8.0-beta.2. The reply thanks the reporter, names the beta and says that the issue can be opened again. Closing the issue is no proof for this task: criterion #4 stays open. The option said that the reporter has not confirmed the repair.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed under the maintainer rule of 2026-12-17 (landed code, published beta v1.8.0-beta.1, bench AC met by host test). AC1 to AC3 and AC5 ticked earlier; AC3 is the host test tests/test_ha_force_update.py on otgw-1.x.x, red on v1.7.11 and green on the fix, with the 1.x build exit 0 and evaluate.py --quick 0 failed (notes). Waived: AC4 (bench), waiver line quoted in the notes. Residual risk: no 1.x unit confirmed that HA records an unchanged outside temperature after the setting is on. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
