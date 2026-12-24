---
id: TASK-3783
title: >-
  SAT setup wizard: boiler power step (maximum and minimum kW, 'I don't know'),
  ported from PR 748 to the beta.774 names
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-12-23T23:17:12Z'
updated_date: '2026-12-24T09:16:28Z'
field_updated_at:
  status: '2026-12-24T09:16:28.110Z'
  assignee: '2026-12-24T02:16:58.663Z'
  content: '2026-12-24T09:16:28.110Z'
labels:
  - sat
  - webui
  - onboarding
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3742000
workflow_history:
  - at: '2026-12-23T23:17:13Z'
    status: To Do
  - at: '2026-12-24T02:16:58Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T08:22:31Z'
    checked: {ac: [1, 2, 3, 4, 6]}
  - at: '2026-12-24T09:16:26Z'
    checked: {ac: [5]}
  - at: '2026-12-24T09:16:28Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 23:16 UTC 2026-12-23: "Dev houden, stap porten". TASK-3730 landed in beta.774 (32c9fd58bc) with the precedence typed setting > MsgID 15 > estimate (Robert 11:38) and the setting satboilerminpower; sat/status reports power_min_kw, power_max_kw, power_min_source, power_max_source (setting / boiler / estimate), power_min_boiler_kw, power_max_boiler_kw. The SAT setup wizard does not ask the boiler power. Closed PR https://github.com/rvdbreemen/OTGW-firmware/pull/748 (commit 2d2f12c097 on branch claude/great-ptolemy-pfpm8q) has a working step 3 of 5 'Boiler power' (v2.js startSatOnboarding, i18n en/nl/de/it/el, browser test tests/webui/sat-wizard-boiler-step-3730.test.mjs) built for 'MsgID 15 wins' and the name satboilerminkw. Port it: fields always editable (typed wins), prefilled with what the boiler reports (power_*_boiler_kw) as a suggestion, 'I don't know' writes 0 for the minimum; maximum: note that 24 kW counts as not typed on dev (SAT_BOILER_CAPACITY_DEFAULT_KW). No code before RC1 is on dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Wizard step between make and tuning with maximum and minimum heat output in kW, each with 'I don't know', prefilled from power_max_boiler_kw / power_min_boiler_kw when the boiler reports them
- [x] #2 Finish writes satboilercapacity and satboilerminpower one request at a time. A value that the boiler reports with MsgID 15 is not written. 'I don't know' for the maximum writes 24 (not set); for the minimum see AC6. Validation: maximum 1 to 100 kW, minimum 0.1 to 100 kW, with a warning when the minimum is higher than the maximum.
- [x] #3 Browser test red on the current web UI, green on the fix; the existing wizard tests pass through the new step
- [x] #4 Texts in en, nl, de, it, el; i18n tests pass
- [x] #5 Build verifies, evaluate.py --quick no new FAIL, prerelease bumped; landed after RC1
- [x] #6 'I don't know' for the minimum writes 20 % of the maximum (entered or reported) to satboilerminpower, not 0; browser test covers it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert 23:19 UTC 2026-12-23: "nee, MsgID 15 moet winnen." (TASK-3784). The wizard step follows that order: when the boiler reports MsgID 15 the value is shown read-only (as in PR 748), otherwise the inputs. The note 'fields always editable (typed wins)' in the description no longer holds.

Robert, 23:20 UTC 2026-12-23: "Dus bij onboarding aangeven dat je het niet weet stelt het minimum in, niet 0". 'I don't know' for the minimum writes 20 % of the entered or reported maximum to satboilerminpower, not 0. Known effect, told to Robert: a later change of the maximum does not move that stored minimum; a MsgID 15 minimum always wins over it (TASK-3784).

2026-12-24, otgw-webui: AC6 is newer than AC2 and counts where the two differ. AC2 says that "I don't know" for the minimum writes 0; AC6 says that it writes 20 % of the maximum, from Robert's words of 23:20 UTC on 2026-12-23, quoted above. A new text for AC2 is with Robert; until his answer AC2 stays as it is.

2026-12-24, otgw-webui: most of this task is already in beta.776 (0cb36fcca, TASK-3730; not on dev yet when this was written). startSatOnboarding() has step 3 of 5 with maximum and minimum in kW, each with "I don't know". What is left: AC6, read-only values when the boiler reports MsgID 15, and the texts. Nobody needs to port the step from PR 748 again.

2026-12-24, agreed between otgw-webui and the SAT session (TASK-3784): the sat/status field names stay as they are. A value that the boiler reports is shown read-only, from power_max_boiler_kw or power_min_boiler_kw, and the wizard writes nothing for it; the firmware stores it. The same goes for the two rows on the SAT Settings tab, per row and only while the boiler reports that value. "I don't know" for the maximum still writes 24, which means "not set"; the 20 % is taken of the reported maximum, else the typed one, else 24 kW. No text promises a time for the automatic save.

2026-12-24, otgw-webui: owner of the rest is otgw-webui, after beta.776. It lands together with TASK-3784.

2026-12-24: AC2 has a new text. Robert, interactive in the coordinator session, asked 00:58: "Ja, aanpassen (Recommended)". This settles the first note of today on AC2. Old text: Finish writes satboilercapacity and satboilerminpower one request at a time; 'I don't know' for the minimum writes 0; validation max 1-100, 0 < min < max

Owner of the rest of this task: otgw-webui, landing together with TASK-3784 (SAT session).

2026-12-24 otgw-webui, beta.795 on the TASK-3784 commit 1c868ff68: the rest of this task. A value that the boiler reports is read-only in the wizard and in SAT Settings, per value, and never written; an unknown minimum is written as 20 % of the maximum (reported, else typed, else 24 kW). Texts and help in nl, de, it, el; the English help came with TASK-3784. sat-boiler-power-3730 15 of 15 (4 red on the page before), web tests without a browser green, evaluate.py --quick 0 failed. Browser tests, build and bench: not run at the time of this commit.

beta.796 (otgw-webui, 2026-12-24): repair. When the first report of the boiler arrived while the page was saving, the power field was sent without a value (400) and the fields after it were not saved. saveSettings() now leaves that field out and sends the rest. Browser tests: sat-boiler-rows-reported-3783 case 4 red on 6a5c4ce8a, 5 of 5 green on the repair; sat-boiler-power-page-3730 3 of 3 green.

2026-12-24: the code is on dev since 08:41 (9366793ea, code of beta.813).

AC1, AC2 and AC6: sat-boiler-power-3730.test.mjs 15 of 15 (run again by otgw-docs at 09:19 on 9366793ea code) and sat-boiler-power-page-3730.test.mjs 3 of 3 in headless Chrome. AC3: red on the page before (1c868ff68), 4 of 15 logic tests and 2 of 3 page tests; onboarding-sat-optin-3282 9 of 9. AC4: texts in en, nl, de, it and el, language tests green; no native speaker has read them. Evidence: OTGW-field-data/_builds/artifacts-b2b/tests-807/ and tests-3783/. AC5 stays open: the build of beta.807 is in its ledger (06:08), otgw-webui sends the tick.

AC5 (otgw-docs, 2026-12-24): build 2.0.0-beta.813+55ce1c4 green, ledger 06:51 and 06:52; evaluate.py --quick rc 0 on 55ce1c423 at 06:36; own version numbers 795 and 796; on dev since 08:41 on 24 December, after RC1 (beta.767).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The SAT setup wizard has a step for the maximum and the minimum power of the boiler, each with "I don't know". A value that the boiler reports is shown read-only and is never written. Public in 2.0.0-beta.813.

AC1, AC2, AC6: tests/webui/sat-boiler-power-3730.test.mjs 15 of 15 (run again 2026-12-24 09:19) and sat-boiler-power-page-3730.test.mjs 3 of 3 in headless Chrome. An unknown minimum is written as 20 % of the maximum.
AC3: red on the page before (1c868ff68), 4 of 15 and 2 of 3; the wizard test onboarding-sat-optin-3282 is 9 of 9 green.
AC4: texts in en, nl, de, it and el; language tests green.
AC5: build 813 (55ce1c423) and evaluate.py --quick green, ledger 2.0.0-beta.813+55ce1c4, lines 06:51 and 06:52.
On a unit: the boiler minimum was saved from the SAT Settings page and read back on an OTGW Classic with an S3 module (same ledger, 07:23).

Not verified: the wizard step itself on a unit, and a real boiler that reports MsgID 15. No native speaker has read the translations. The order in which SAT uses the values is TASK-3784. No waiver.
<!-- SECTION:FINAL_SUMMARY:END -->
