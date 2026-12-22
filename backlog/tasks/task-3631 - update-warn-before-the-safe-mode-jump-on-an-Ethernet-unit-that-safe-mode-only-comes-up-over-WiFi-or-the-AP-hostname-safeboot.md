---
id: TASK-3631
title: >-
  /update: warn before the safe-mode jump on an Ethernet unit that safe mode
  only comes up over WiFi or the AP <hostname>-safeboot
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T09:44:32Z'
updated_date: '2026-12-22T01:30:25Z'
labels:
  - bug
  - webui
  - ota
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3624000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester report 2026-12-21, fw 642: /update advanced safe mode does not come back on the Ethernet IP. The safeboot app has no Ethernet driver (safeboot/platformio.ini lib_deps: Update, WebServer, Preferences); it joins the stored WiFi (safeboot/src/main.cpp:197-201, 30 s wait) or opens the AP '<hostname>-safeboot' (main.cpp:204-209). Decision (coordinator, 2026-12-21, Robert informed afterwards): option B for 2.0.0, a UI text before the jump; option A (Ethernet in safeboot) is a separate 2.1.0 task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On a unit with networkmode Ethernet, /update shows before the safe-mode jump: safe mode works over WiFi or the AP <hostname>-safeboot after 30 s, not over Ethernet
- [x] #2 The text does not appear on a WiFi unit
- [x] #3 Screenshot of both cases as evidence
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
update.html already had an Ethernet note in the one-action flow (vague: 'may come up at another address') but none in the Advanced 'Restart into the firmware updater' box and confirm, which is the path the tester used. Add a pure U.safebootNetNote(s) to updLogic (text only for networkmode Ethernet, hostname fallback OTGW2), use it for the one-action note and in the manual box (own paragraph) and its confirm; on Ethernet drop 'at the same address' from the manual text. The page has no i18n (plain English like the rest of update.html). Red/green: tests/webui/update-safeboot-ethernet-3631.test.mjs (logic, source wiring, real page in Chrome against a fake gateway for Ethernet and WiFi, screenshots with OTGW_SHOT).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence (2026-12-21): node --test tests/webui/update-safeboot-ethernet-3631.test.mjs on the parent page (OTGW_UPDATE_HTML = HEAD copy): pass 1, fail 7 (the one pass is the WiFi Chrome case, correct on the old page). On the fix: pass 8, fail 0, Chrome cases included (real update.html, fake gateway, synthetic unit 'bench', networkmode Ethernet / WiFi). Mutant (netNote removed from the confirm): fail 1. All 16 tests/webui/update-*.test.mjs green on the fix; update-auto-return needed safebootNetNote in its fake OTGWUpd (it failed with 'U.safebootNetNote is not a function'; assertions untouched). Python update tests (firmware_ota_path, fs_update_keep, partition_mirrors, update_page_back_link, webui_pages): OK. Screenshots (synthetic data) kept locally in wt-dev2-evidence/3631: new-update-safeboot-ethernet-top.png and -manual.png show the note in the one-action notes and in the Advanced box before the Restart button; new-update-safeboot-wifi-top.png and -manual.png show no note and the original 'at the same address' text. Not verified: a real OTGW32 on Ethernet serving the page (the device serves the same gzipped update.html; bench time is with the epic).

Push 2026-12-21: the push-gate refused dccebcd2f on an ipv4 hit, 192.168.4.1 at webui/update.html:420 (the new Ethernet note). Pushed with the gate's logged exception on the coordinator's word: OTGW_PREPUSH_SKIP="192.168.4.1 is the default SoftAP address of the safeboot updater (Arduino core default), already in update.html:436-437; a public constant, no user address". Gate line: "[push-gate] skipped: ... (2 commits, 1 would be refused)", 6383ea69e..dccebcd2f HEAD -> dev. safeboot/src/main.cpp does not contain the literal; the address is the Arduino core SoftAP default.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All three ACs met. Commit dccebcd2f, in public betas v2.0.0-beta.694 and v2.0.0-beta.706.

AC1 and AC2: Tests rerun 2026-12-22 on origin/dev c0e1f5017 (src and tests identical). node --test tests/webui/update-safeboot-ethernet-3631.test.mjs: 8 pass, 0 fail, 0 skipped, with the real update.html in Chrome against a fake gateway for networkmode Ethernet and WiFi. On the parent page the notes record 1 pass and 7 fail (2026-12-21).
AC3: screenshots with synthetic data in wt-dev2-evidence/3631 (local). new-update-safeboot-ethernet-manual.png opened 2026-12-22: the note stands in the update box and above the button Restart into the firmware updater. new-update-safeboot-wifi-manual.png opened: no note, the text says at the same address.

Residual: not seen on a real wired unit.
<!-- SECTION:FINAL_SUMMARY:END -->
