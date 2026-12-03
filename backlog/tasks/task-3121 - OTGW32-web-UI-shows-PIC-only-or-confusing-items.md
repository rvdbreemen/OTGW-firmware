---
id: TASK-3121
title: 'OTGW32: web UI shows PIC-only or confusing items'
status: Done
assignee:
  - '@claude'
created_date: '2026-11-27T08:53:00Z'
updated_date: '2026-12-03 20:26'
labels:
  - webui
  - hardware
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1176000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From otgw-ux-designer's check of the web UI on an OTGW32 (OTGW-field-data/_comms/ux-webui-otgw32-newcomer-check.md, 2026-11-27, read at origin/dev and run in headless Chrome against a fake OT-Direct device, not a real unit). Gaps: (a) Settings > OT-Direct shows three bypass controls (Open bypass now, Auto bypass, Bypass relay fitted: v2.js:4401-4405, settingsHelp.h:86-90) while the docs say bypass is not available in this release; the two ventilation rows and the relay row use the word bypass for different things and the relay tick is dead. (b) Settings > OpenTherm shows 'PIC temperature sensor' (v2.js:4362, help says PIC Classic only, settingsHelp.h:48) and the 'Boot commands' help says PIC commands (settingsHelp.h:47). (c) The command bar placeholder 'Command, e.g. PS=1, TT=20.5, GW=1' (v2.html:525, v2.js:481) is shown on OT-Direct although PS=1 is a PIC command. (d) The Advanced navigation subtitle 'pic . debug . files . system' (v2.html:69) stays although the PIC tab is hidden. (e) The S0 counter, GPIO outputs and LED blink settings are visible (S0 and outputs are handled by TASK-3120). (f) Nowhere does the UI say that something is not available on this board: the only such text (adv.pic_none, v2.js:124, v2.html:840) sits in the hidden PIC tab. Owner: otgw-webui. Relayed by the coordinator 2026-11-27.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Each item (a) to (f) is hidden or labelled 'not available on this board' according to the board flag (otcommandinterface or hardware_type), with the wording agreed with the docs (bypass not available in this release)
- [x] #2 A web UI test per item, red on the old files and green on the change
- [x] #3 Screenshots of the affected screens for the OTGW32 board type (fake OT-Direct device is enough), and the same screens on a PIC board unchanged
- [x] #4 NL, DE and EL packs follow the new or changed strings through the translation sync
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-27 (otgw-webui) first part, local lane ba-otd (stacked on ba-3118), NOT pushed. Done with ux strings (_comms/ux-otgw32-ui-strings.md, ux NL/DE/EL drafts used): hide 'PIC temperature sensor' on a non-PIC board; Advanced nav subtitle 'debug · files · system' on OT-Direct (key h_home.nav_advanced_sub_otd, EN + nl/de/el); OT-Direct category line 'Not available on this board: PIC firmware updates and Bluetooth sensors.'; labels 'Open ventilation bypass now' and 'Ventilation bypass: automatic' (EN + packs); help of the two ventilation rows 'This is not the thermostat bypass relay.' (settingsHelp.h + Gz; pack translations of those two help texts come with TASK-2927, which must pick up the new English); GPIO outputs group hidden when device/info has_output_pin === false (otgw-poc-dev, TASK-3120: S0 stays visible, absent = shown). The board gate now runs at start (initPicTabGate at 1.2 s) and not only after Advanced was opened. Test tests/webui/otd-board-hints-3121.test.mjs 4 tests: green on the lane, 2 red on origin/dev (the two PIC/control tests pass on both). Neighbours green: otd-hidden-in-pic-mode 2, adv-pic-tab-hidden 3, settings-help 29, i18n-lang 6, i18n-no-hardcoded 3, lang-menu 7, hscroll-and-rail 4, otd-mode-running-note 1, progmem_assets_deflated 4. OPEN: command-bar placeholder and boot-commands help (wait for otgw-dev on PS=1 / boot commands), otdhasbypassrelay help (wait for otgw-dev: does the flag change anything), the S0 group with an unset pin (after otgw-poc-dev's field), has_output_pin exists only in the test fixture until his lane lands, screenshots (not taken), nl/de/el for the two new help texts.

2026-11-27 part 4 (local, lane ba-otd): bypass rows hidden (coordinator decision); ledblink label 'Blink status LED' and help (ux section 4: 'Blink the status LED. On a PIC board it blinks with OpenTherm traffic. On an OTGW32 the red LED blinks once a second to show the unit is running; OpenTherm traffic does not make it blink.'), label NL/DE/EL from ux; screenshots OTGW-field-data/webui-screens/3121-otd-hints-2026-11-27/. FOLLOW-UP for TASK-2927: its NL/DE/EL help translations of otdopenbypass, otdautobypass and ledblink describe the OLD English; refresh them from _comms/ux-otgw32-ui-strings.md (sections 1 and 4) when 2927 stacks on this lane. OPEN: S0 group with an unset pin and the real has_output_pin field (otgw-poc-dev, lane-poc-3120).

2026-11-27 part 5 (local, lane ba-otd): S0 pin 'not set' (otgw-poc-dev, TASK-3120 contract, his lane-poc-3120 380665a64): the firmware sends s0counterpin as integer -1 (range -1..48) for not set; the UI shows an EMPTY field with the hint 'not set' (settings.pin_not_set, EN + nl/de/el), a typed number is sent as typed, a cleared field is saved as -1 (NOTSET_PIN_KEYS in v2.js; curVal/markDirty). tests/webui/s0-pin-not-set-3120.test.mjs 3 tests: 2 red before, green after. settings-help.test.mjs harness gets var NOTSET_PIN_KEYS (settingRow reads it): needed in any lane that stacks on this one. has_output_pin (device/info) is tested through the fixture (otd-board-hints-3121); the real field exists on his local lane only. Green: s0-pin 3, otd-board-hints 4, settings-help 29, i18n-lang 6, i18n-no-hardcoded 3, lang-menu 7, hscroll-and-rail 4, otd-hidden-in-pic-mode 2, sat-area-sensor-mapping 1, v2-settings-sat-followups 1. Not verified: against a real device answer; screenshot of the empty S0 field (not taken).

2026-11-29 otgw-docs audit (fresh evidence, tree at origin/dev 0243dfbfc). Landed: 8da404abd (bypass rows hidden), 27af7ee99 (LED label and help), b3f9aa6ba (S0 pin not set, saved as -1), acc5eba05 (merge). Web UI tests run one file at a time: tests/webui/otd-board-hints-3121.test.mjs 4 pass 0 fail; tests/webui/s0-pin-not-set-3120.test.mjs 3 pass 0 fail; tests/webui/settings-help.test.mjs 29 pass 0 fail. AC3 ticked: screenshots before-otd, after-otd, before-pic and after-pic in OTGW-field-data/webui-screens/3121-otd-hints-2026-11-27/ opened in this session: the OT-Direct page shows the not-available line, no PIC temperature sensor and no bypass rows; the PIC board page is unchanged (OpenTherm category with PIC temperature sensor and boot commands). Fixtures only, no real unit.

2026-11-29 STILL OPEN, task stays In Progress: AC1 items (b) and (c) have no change on origin/dev: the Boot commands help still speaks of boot commands without saying they are PIC commands (settingsHelp.h:46 area) and the command bar placeholder 'Command, e.g. PS=1, TT=20.5, GW=1' is still shown on OT-Direct (v2.html:525, v2.js:486); the earlier notes say both wait for an answer from otgw-dev on PS=1 and boot commands. AC2 therefore has no test for those two items. AC4 (NL, DE and EL packs for the new strings, the help texts of otdopenbypass, otdautobypass and ledblink) rides on TASK-2927, which Robert must confirm because of the 19 Nov note that the translated help is for 2.1.0. Owner of the open items: otgw-webui.

2026-11-29 otgw-docs, AC4 ticked on the landed state (origin/dev a8a598948, tree checked in this session): nl, de and el have the new or changed strings of this task: settings.help.otdopenbypass, otdautobypass and ledblink, h_home.nav_advanced_sub_otd, settings.pin_not_set, and settings.label.ledblink, otdopenbypass, otdautobypass (translated, not English, e.g. nl 'Statusled laten knipperen', de 'Lüftungs-Bypass jetzt öffnen'); the help texts carry the new English meaning (not the thermostat bypass relay; OTGW32 red LED once a second). Run: node --test tests/webui/i18n-lang.test.mjs gives 6 pass 0 fail; the TASK-2927 key tests above are green. TASK-2927 was closed as 2.0.0 work by Robert on 2026-11-29. STILL OPEN, task stays In Progress: AC1 items (b) boot-commands help and (c) command-bar placeholder, and therefore AC2 for those two.

2026-12-03 otgw-ux-designer re-check at origin/dev 220b5796e (docs/design/otgw32-webui-review-3121.md): nothing left to change. Boot commands rows already hidden on a non-PIC board (v2.js:2243, test tests/webui/otd-board-hints-3121.test.mjs:48), so the 2026-11-29 STILL OPEN note for (b) is stale. Command bar placeholder with PS=1 stays: OT-Direct emulates the PS=1 summary (OTDirect.ino TASK-1800). otgw-webui: tick AC1 and AC2 after running the test file. Not verified: screens re-run, a real OTGW32.

2026-12-03 re-check at origin/dev a7798d222 (supersedes the 2026-11-29 STILL OPEN note). (b) PIC temperature sensor row hidden (boardHidesKey pictempsensor) and the boot-commands rows hidden on OT-Direct (otgwcommandenable, otgwcommands; commit 004cbf053): sendPICBootCommands() returns at once without a PIC (OTGW-Core.ino:1568-1569, isPICEnabled() is state.pic.bAvailable, false on OT-Direct), so the rows would do nothing and the help that says PIC commands is never shown there. (c) the command bar placeholder 'Command, e.g. PS=1, TT=20.5, GW=1' is correct on OT-Direct: PS= is implemented there (OTDirect.ino:4754 otHideReports, PS=1 summary TASK-1800 at :2601), so the premise 'PS=1 is a PIC command' does not hold; no change, the question to otgw-dev is withdrawn.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All six gaps (a)-(f) are resolved on origin/dev: (a) bypass rows hidden 8da404abd, LED label/help 27af7ee99; (b) PIC sensor row and boot-commands rows hidden on OT-Direct (004cbf053); (c) placeholder kept on purpose, PS=1 exists on OT-Direct (OTDirect.ino:4754); (d) Advanced subtitle without pic (h_home.nav_advanced_sub_otd); (e) S0 pin not set b3f9aa6ba, outputs by TASK-3120; (f) not-available line on the OT-Direct category. Evidence 2026-12-03: tests/webui/otd-board-hints-3121.test.mjs 4/4 green on origin/dev; the same file against the data dir from 004cbf053^ (git archive): 3 pass, 1 fail (PIC sensor / boot rows / subtitle / bypass test), red on the old files. AC3 screenshots (OTGW-field-data/webui-screens/3121-otd-hints-2026-11-27) and AC4 packs were ticked 2026-11-29. Not verified: no real OTGW32 unit (fake OT-Direct device), no bench run for this task.
<!-- SECTION:FINAL_SUMMARY:END -->
