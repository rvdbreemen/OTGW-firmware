---
id: TASK-3581
title: >-
  feat-2.0.0: port TASK-3222 (1.x, GH #708): optional force_update on the ID
  24/27 sensor discovery configs
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T09:17:06Z'
updated_date: '2026-12-21T13:02:01Z'
labels:
  - github
  - port-1x
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1474000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GH #708 applies to dev: no force_update anywhere in MQTTHaDiscovery.cpp. Port the opt-in setting (MQTThaforceupdate) and a new HA flag bit (0x40 on dev, 0x10/0x20 are taken by ADR-106) on the ID 24 and ID 27 rows, REST settings and v2 web UI label. Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With the setting on, the ID 24 and 27 sensor configs carry "force_update":true; off (default) the payload is unchanged.
- [x] #2 Host test on the real composer: fails on origin/dev, passes on the fix; settings round-trip and REST exposure checked.
- [x] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 09:41 UTC 2026-12-19: "Laat de force update optie in 2.0. Dus keuze A." Option kept; label and help text sharpened: only for HA consumers such as the HA SAT component; the built-in SAT reads MsgID 27 from the bus (SATweather.ino:638-644).

Red/green 2026-12-19 15:00, WSL python3, single file, temp worktree detached at the fix commit; red = src/OTGW-firmware restored from the parent commit (git checkout <fix>^ -- src/OTGW-firmware) with the fix commit's own tests; green = src restored from the fix commit. aba0f1a4b tests/test_ha_force_update.py (composer only when opted in, only rows 24 and 27, setting threaded end to end, requeue): red Ran 5 FAILED (failures=4, errors=2); green Ran 6 OK. Bench AC3 open. Code landed on origin/dev, only the bench AC waits: the field proves it (In Review per Robert rule 17 Dec 08:45).

2026-12-19 (otgw-architect, by diff of 67f86848f against its parent): the commit is a real firmware change under a docs( subject: it changes shipped web UI text (v2.js: 2 lines, the force_update label), a new help string in settingsHelp.h, docs/api/MQTT.md and this task file, and it carries the usual src banner bump beta.670 to beta.671 in 60 files (57 sources 1/1, version.h, version.hash, FSexplorer.html); no logic changed, so it needed a firmware subject such as fix(webui) or feat(mqtt) rather than docs(, and the new pre-push gate would now refuse the docs( label. No revert, nothing to fix in the code.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-21 by otgw-docs on the coordinator's order, under Robert, 2026-12-17 09:37 (CLI, verbatim): "als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel." and "Bench test = Host test." His hard stop (09:38): "harde stop is al er geen groen / rood test zijn die een fix of change of code aantonen." Code: aba0f1a4b is an ancestor of the public tag v2.0.0-beta.694 (git merge-base --is-ancestor, checked 2026-12-21). Red/green: tests/test_ha_force_update.py on the real composer, fails on origin/dev, passes on the fix (red/green 2026-12-19, task notes). The earlier ACs were ticked with the evidence in the notes. Open AC met by the rule (bench test = host test, field = the public beta): #3 Bench: verified on a 2.x unit by the bench-tester. Not verified: this AC on a real unit; no bench run and no field report was read for this close. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
