---
id: TASK-3783
title: >-
  SAT setup wizard: boiler power step (maximum and minimum kW, 'I don't know'),
  ported from PR 748 to the beta.774 names
status: To Do
assignee: []
created_date: '2026-12-23T23:17:12Z'
updated_date: '2026-12-23T23:20:22Z'
field_updated_at:
  content: '2026-12-23T23:20:22.764Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 23:16 UTC 2026-12-23: "Dev houden, stap porten". TASK-3730 landed in beta.774 (32c9fd58bc) with the precedence typed setting > MsgID 15 > estimate (Robert 11:38) and the setting satboilerminpower; sat/status reports power_min_kw, power_max_kw, power_min_source, power_max_source (setting / boiler / estimate), power_min_boiler_kw, power_max_boiler_kw. The SAT setup wizard does not ask the boiler power. Closed PR https://github.com/rvdbreemen/OTGW-firmware/pull/748 (commit 2d2f12c097 on branch claude/great-ptolemy-pfpm8q) has a working step 3 of 5 'Boiler power' (v2.js startSatOnboarding, i18n en/nl/de/it/el, browser test tests/webui/sat-wizard-boiler-step-3730.test.mjs) built for 'MsgID 15 wins' and the name satboilerminkw. Port it: fields always editable (typed wins), prefilled with what the boiler reports (power_*_boiler_kw) as a suggestion, 'I don't know' writes 0 for the minimum; maximum: note that 24 kW counts as not typed on dev (SAT_BOILER_CAPACITY_DEFAULT_KW). No code before RC1 is on dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Wizard step between make and tuning with maximum and minimum heat output in kW, each with 'I don't know', prefilled from power_max_boiler_kw / power_min_boiler_kw when the boiler reports them
- [ ] #2 Finish writes satboilercapacity and satboilerminpower one request at a time; 'I don't know' for the minimum writes 0; validation max 1-100, 0 < min < max
- [ ] #3 Browser test red on the current web UI, green on the fix; the existing wizard tests pass through the new step
- [ ] #4 Texts in en, nl, de, it, el; i18n tests pass
- [ ] #5 Build verifies, evaluate.py --quick no new FAIL, prerelease bumped; landed after RC1
- [ ] #6 'I don't know' for the minimum writes 20 % of the maximum (entered or reported) to satboilerminpower, not 0; browser test covers it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert 23:19 UTC 2026-12-23: "nee, MsgID 15 moet winnen." (TASK-3784). The wizard step follows that order: when the boiler reports MsgID 15 the value is shown read-only (as in PR 748), otherwise the inputs. The note 'fields always editable (typed wins)' in the description no longer holds.

Robert, 23:20 UTC 2026-12-23: "Dus bij onboarding aangeven dat je het niet weet stelt het minimum in, niet 0". 'I don't know' for the minimum writes 20 % of the entered or reported maximum to satboilerminpower, not 0. Known effect, told to Robert: a later change of the maximum does not move that stored minimum; a MsgID 15 minimum always wins over it (TASK-3784).
<!-- SECTION:NOTES:END -->
