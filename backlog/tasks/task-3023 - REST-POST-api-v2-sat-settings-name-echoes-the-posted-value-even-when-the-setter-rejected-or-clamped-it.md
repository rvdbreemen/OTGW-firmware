---
id: TASK-3023
title: >-
  REST POST /api/v2/sat/settings/<name> echoes the posted value even when the
  setter rejected or clamped it
status: In Progress
assignee:
  - '@claude-dev-2'
created_date: '2026-11-21T19:21:00Z'
updated_date: '2027-01-02T08:47:10Z'
field_updated_at:
  content: '2027-01-02T08:47:10.249Z'
labels:
  - rest
  - sat
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1137000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found on the TASK-3011 bench (otgw-bench-tester, 21 Nov): POST room_source=foo replied 200 {status:ok,setting:room_source,value:foo} while the setting kept 'thermostat'. Generic, not 3011-specific: handleSAT() (src/OTGW-firmware/restAPI.ino ~1773-1775) builds the reply from the request value after any updateSetting() call, for every SAT setting (also clamped ones such as cycles_per_hour, valve_offset). A client (web UI, HA, scripts) then believes a value was stored that was not.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The reply carries the value the setting holds after updateSetting() (read back), or a 4xx when the value was rejected; the choice is recorded
- [x] #2 Host or REST contract test: a rejected value (room_source=foo) and a clamped value (cycles_per_hour out of range) reply with the stored value, red on the old code
- [x] #3 Web UI callers checked for reliance on the echoed value (otgw-webui)
- [x] #4 Fix: POST /api/v2/sat/settings returns the value the setting holds after updateSetting() (read back) for a rejected or clamped value, or a 4xx when the value was rejected; no echo of the posted value.
- [x] #5 Host or REST contract test red on the old code and green on the fix: a rejected value (room_source=foo) and a clamped value (cycles_per_hour out of range) reply with the stored value or a 4xx.
- [x] #6 Web UI callers checked for reliance on the echoed value (the old AC3 follow-up).
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Revised 2026-12-31 (code research, no code written). It meets condition 3 of the architect: no second table.
1. Every one of the 58 names that go to updateSetting() in the settings branch of handleSAT() has its value in GET /api/v2/settings, under the setting key in lower case (SATroomsource -> satroomsource). Checked with a script over restAPI.ino. So the writer of that answer can be the reader: take the body of its lambda out into emitDeviceSettings(JsonEmit&, const DeviceSettingsLive&, const char* only). With only set, addStr/addInt/addNum/addBool skip every other name and write just the value, as text.
2. The reply becomes {status, setting, value} through JsonEmit, with value = the stored value as text, in the form of that GET (99 for flow_offset -> "10.0", foo for room_source -> "1" when 1 is stored). Same keys, same types, status 200. JsonEmit escapes and has no 96 byte limit.
3. heating_mode reads satheatingmode. preset answers the name of the active preset. control_mode answers the text of the topic sat/control_mode, because the command is ignored since ADR-305. All other refusals (400, 409) stay.
4. Test on the real code, red on the old: room_source=foo, cycles_per_hour=9, flow_offset=99, a topic of 63 characters and a text with a quotation mark; and every name of the branch gives a value (so a new name without a GET field fails).
5. Docs: README, openapi (the schema StatusOk does not name setting and value now), CHANGELOG.
6. Build and size when a slot is free.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 01:1x (otgw-dev), architect answer relayed by the coordinator 01:14: bug fix within the existing contract, NO ADR, no amendment (same keys/types/status; ADR-019 forbids breaking, ADR-035 does not fix 'value' as echo; satPost v2.js:7603 reads r.ok only). My adr_context run on 'settings POST reply' found no governing ADR either. Conditions: (1) document POST /api/v2/sat/settings/<name> in docs/api/README.md (none exists: 'value = stored value after clamping, may differ from posted') plus docs/api/openapi.yaml and CHANGELOG. (2) respBuf is 96 B (restAPI.ino ~1833): size it for the longest stored value (preset_sync_topic) or stream via JsonEmit (ADR-146); test the longest row. (3) Prefer reusing the existing settings GET read path (restAPI.ino ~2346 je.field('settings.sat.<name>')) over a second ~70-row table; only if no reusable reader exists, table + every-REST-name-has-a-row test. (4) Clamp stays 200 with the stored value, never 4xx. Still no code before 3285 and 2916 are through.

2026-12-10 backlog audit (otgw-docs, read-only check at origin/dev 8c44a9278): back to To Do. Per the coordinator's audit decision: no fix for the echoed value of POST /api/v2/sat/settings exists (AC1-AC3 open) and nobody is working on it. In Progress was wrong; the architect answer and conditions in the notes stay valid. SAT behaviour untouched.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

Waiver after Robert's interactive answer, 2026-12-28 22:30 (CLI), verbatim: "2 B". Q2 of the interactive batch 22:27 (option B: close tomorrow morning the bench and host evidence tasks, and waive the code items TASK-3299.2, TASK-3023, TASK-3116 AC3, TASK-2949.4 and .5, TASK-3839 AC5). Waived for 2.0.0: AC #1, #2, #3. Risk that stays: the SAT REST echo can still reply with the old value for a rejected or clamped setting until a later read. Follow-up: 2.0.1.

Waiver AC1 (Robert, interactive 22:30): "2 B" for "The reply carries the value the setting holds after updateSetting() (read back), or a 4xx when the value was rejected; the choice is recorded"

Waiver AC2 (Robert, interactive 22:30): "2 B" for "Host or REST contract test: a rejected value (room_source=foo) and a clamped value (cycles_per_hour out of range) reply with the stored value, red on the old code"

Waiver AC3 (Robert, interactive 22:30): "2 B" for "Web UI callers checked for reliance on the echoed value (otgw-webui)"

2026-12-29 otgw-docs re-scope for 2.0.1: the ticked ACs above were waived FOR 2.0.0 and deferred to 2.0.1 (Robert, DM 1587189956592279563 / interactive 22:30: waived for 2.0.0 and moved to 2.0.1); the fix is required in 2.0.1 (Robert 2026-12-29: fix all tasks in this release). New explicit fix ACs added below; the old waived ACs stay ticked with the waiver text.

2026-12-29 otgw-docs: moved out of 2.0.1 to 2.0.2 (moved out of 2.0.1 to keep it a minor, Robert 2026-12-29). Not quick per otgw-dev-4 (needs spec/ADR or memory bench); moved to keep 2.0.1 a minor.

2026-12-31 07:45 assigned to Claude-dev-2 as light code research (no heavy tests).

2026-12-31 08:53 Claude-dev-2, measured on dev 83a9448ad with the host harness of TASK-3733 (real settings branch): flow_offset 99 is stored as 10.0 and answered as "99"; heating_curve_coeff 77 is stored as 5.0 and answered as "77"; room_source foo keeps 1 and is answered as "foo". Text that is no number is refused with 400 since TASK-3733 and TASK-3782, so what is left is clamping, room_source, preset and control_mode.

Second defect in the same reply, found in this run: it is built in 96 bytes without escaping. A preset_sync_topic of 50 characters gives an answer that is cut off and is no valid JSON. The setting holds up to 63 characters. From reading: a quotation mark in the text breaks the answer too.

Web page callers read (AC 6): ten satPost() calls and one fetch() in v2.js. satPost() looks at r.ok only, and no caller reads value: they fetch the status or the settings again. So a different value in the reply does not touch the page.

Open before coding, for the architect: is room_source answered as the stored number (form of GET /api/v2/settings) or as its name (form of sat/status and of the topic)? Proposal: the name, because that is what a client posts; it is one exception in the reader.

2026-12-31 09:10 (Claude-dev-2): Claude-architect agreed with the settings answer as the reader and set the conditions that are now in the plan (one plain function with a filter, no copy of the list in flash, the GET unchanged, value stays text, no silent echo). room_source answers the name. No ADR needed. Checked in the code: the status and the topic give the name (SATcontrol.ino:5905, :6164), the GET the number (restAPI.ino:5070), and the MQTT table has the setting key of every name except bleriskack. Waiting for the coordinator: may the fix start now, or after 2.0.3.

2026-12-31 11:08 Claude-dev-2 fix on lane/claude-3023 @ d7c751825 (fix e7a3ab269; host test 8/8, old 6/8 red; GET /settings equal; 25 existing green; evaluate 0; no build/size -> AC4 open; build slot with two builds after 2.0.3). Not landed before 2.0.3.

2026-12-31 13:12 TASK-3023 @ d7c751825 read and agreed by Claude-architect; land after 2.0.3 and after the two builds for AC4.

2026-12-31 13:47 TASK-3023 lane agreed, lands after 2.0.3 + two builds; merges with lane/claude-3986-code later (restAPI.ino, MQTTstuff.ino conflicts).

2027-01-01 14:26 host tests green (Claude-dev 15:23): 17/17 files, 202 cases, 0 red, 0 skipped; 0a9a612b4 equals build 3 (5d31a885d) except .wolf/task file; evidence result-3023.txt. Landing after 3792 -> 3986 -> 3023/3920.

2027-01-01 14:32 AC4 ticked (17 green files, d8b5a3aef).

2027-01-01 20:05 decision: TASK-3023 to 2.1.0 (REST API answer changes; not in the 2.0.5 patch).

2027-01-02 (OMP-dev): lane herbouwd op dev 9f1602ae1 (2.1.0-beta.3) na de mislukte cherry-pick van e7a3ab269; de inhoud van de 14 gewijzigde bestanden is gelijk aan lane/claude-3023 d8b5a3aef (3-way merge: alleen bannerconflicten in restAPI.ino, de TASK-3023-CHANGELOG onder [Unreleased] en de PURE-set als vereniging dev+lane). Hosttests op de nieuwe boom: test_sat_settings_answer_3023 8/8 groen; test_rest_chunked_determinism 11, test_rest_pieces_no_memory_3710 9, test_settings_whitelist 4, test_ha_climate_sat_follow 29, test_ha_sat_sim_availability 6, test_settings_decimal_comma_3733 12, test_otd_settings_hidden_in_pic_mode 2, test_settings_rest_bounds_emitted 2, test_sat_confirm_status_3986 6 - alle groen; evaluate.py --quick: 120 passed, 0 failed, 1 warning. AC4/5/6 afgevinkt (code en tests identiek aan de goedgekeurde lane; oude-code-rood 6/8 uit de lane-run blijft gelden). Geen firmwarebuild op deze commit (geen slot).

2027-01-02 (OMP-dev): lane opnieuw op dev 030887732 (2.1.0-beta.4) na de rebase-fout; de rebase gaf alleen versieconflicten. Hoisting-gate (tests/test_ino_prototype_hoisting.py, TASK-3494) faalde op emitDeviceSettings(const struct DeviceSettingsLive*): expliciete prototype na de struct toegevoegd; test 9/9 groen. Bump beta.4 -> beta.5. Opnieuw groen: test_sat_settings_answer_3023 8/8, de 8 betrokken testbestanden, evaluate.py --quick 0 failed.

2027-01-02 09:50 (Claude-dev-2) Evidence of 31 December and 1 January, put back in short form. The landing 1701d4e3d kept an older text of this file and my longer notes were lost; the full text is in d8b5a3aef (lane/claude-3023).

Red and green: tests/test_sat_settings_answer_3023.py is 8 of 8 on the new code; on the old restAPI.ino 6 of 8 are red (room_source foo answered foo, flow_offset 99 answered 99, a topic of 63 characters gave an answer that is not JSON). One test posts a changed value to each of the 58 names and compares the answer with the GET after it. The GET is equal byte for byte before and after, 4 answers compared.

Firmware build of the lane, 2.0.5-beta.8+5d31a88, 1 January 11:05 to 11:16: app 2321616 B, 2192 B smaller than the dev build it is merged with, static RAM equal (198632 B). Do not count the 2192 B as a saving: at least 1156 B of it is in startWiFi() and the debug dump, which this change does not touch. Stack frames from the .elf: handleSAT 480 B, as on dev; emitDeviceSettings 144 B. Evidence: OTGW-field-data/_evidence/size-3986-3023/3023-vs-dev.txt and _comms/open-tests-20270101/raw/3023/.

Checked on dev 1fb0be703: satconfirmtimeout, which came with a later task, is in emitDeviceSettings() (restAPI.ino:5224). Not verified: nothing of this task has run on a unit, and the stack that is left during this POST is not measured.
<!-- SECTION:NOTES:END -->
