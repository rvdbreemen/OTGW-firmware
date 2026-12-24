---
id: TASK-3742
title: >-
  Clean up unused and double static buffers outside SAT, about 5.5 KB internal
  RAM
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-23T12:52:15Z'
updated_date: '2026-12-24T13:19:15Z'
field_updated_at:
  status: '2026-12-24T13:19:15.729Z'
  assignee: '2026-12-24T12:56:51.075Z'
  content: '2026-12-24T13:19:15.729Z'
labels:
  - heap
  - firmware
  - rc2-blocker
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3701000
workflow_history:
  - at: '2026-12-24T08:22:02Z'
    checked: {ac: [2]}
  - at: '2026-12-24T12:56:51Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 4, 6]}
  - at: '2026-12-24T13:19:03Z'
    checked: {ac: [3]}
  - at: '2026-12-24T13:19:05Z'
    checked: {ac: [7]}
  - at: '2026-12-24T13:19:15Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 2. All boards. (a) tzProcessor (OTGW-firmware.h:1237) is never used and the AceTime zone cache can go from 3 to 2 slots, not 1: 1176 B. (b) s_dlFlushBuf, the second Dallas label buffer: 2049 B; keep the TASK-1912 behaviour that a POST during the flash write is accepted, with a chunked write or a temporary buffer; name ADR-053 in the choice. (c) TelnetStream is linked and never used: 700 B; also in platformio.ini, build.py and the About text with its language packs. (d) NimBLE ATT prepare-write pool from 64 entries to 1: 756 B; the ADR-185 text only allows CONFIG_BT_NIMBLE macros and must be amended. (e) otSchedule: reorder the fields and use a 16 bit interval, 20 to 12 bytes per entry: 840 B. Sum 5521 B. Each part is its own commit. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. After RC1, to be finished before RC2. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 tests/test_dallas_labels_ram_copy.py and tests/test_sat_markers_ram_copy.py stay green, including the POST during the flash write, and a failed open of the temp file loses no labels and no markers; the change makes no allocation
- [x] #2 ADR-388 is accepted by Robert before part (d) is pushed
- [x] #3 A BLE scan on a PSRAM board still finds the sensors. The two BLE values of this task (the queue for long writes and the places for data exchange) apply after a good build and a BLE scan on a board with PSRAM (ADR-388).
- [x] #4 Schedule intervals and values are identical before and after for every otSchedule entry (host test)
- [ ] #5 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [x] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass
- [x] #7 scripts/check_nimble_overrides.py also checks the two names of ADR-388 that belong to this task and is red without them.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otSchedule: every writer runs on the loop task or in setup() (checked with scripts/graph.py and grep at 28c0929c6: addCommandToQueue() and sendPICSerial() queue a command from another task, OTGW-Core.ino:4083 and :4637), so bit fields are safe and the part saves 1365 B. The comment at OTDirect.ino:836 that names the async_tcp task dates from before TASK-1761.

Added to this task: the second SAT marker buffer (2561 B, boards without PSRAM), in one change with the Dallas buffer. NimBLE pools: try -D MYNEWT_VAL_* build flags first (936 B); only when that does not work is a change of ADR-185 needed.

2026-12-23 otgw-dev-2, two answers of Robert (interactive, 16:28). Question 1: "TASK-3742 (geheugen opruimen), NimBLE-deel: mag een aanvulling op ADR-185 erin, zodat twee BLE-limieten via een bouwvlag kleiner worden? Dat spaart 936 B vast RAM op elk bord (berekend). Waarom nodig: ADR-185 zegt dat BLE-limieten op één plek staan, include/sdkconfig.h. Deze twee zijn vanaf die plek niet te bereiken. De gateway scant alleen en gebruikt ze niet. Huidige regel (ADR-185, blijft staan): "Must not: Put CONFIG_BT_NIMBLE_* overrides back into platformio.ini build_flags; the framework sdkconfig.h overrides them." Nieuwe zin, in een korte nieuwe ADR die ADR-185 aanvult: "A NimBLE host limit that include/sdkconfig.h cannot reach may be set with a -D MYNEWT_VAL_* flag in the shared [env] build_flags of platformio.ini, with the reason next to it and its value checked by scripts/check_nimble_overrides.py."" Answer: "Ja, aanvulling accepteren (Recommended)". Question 2: "TASK-3742, acceptatiecriterium 1 (sensorlabels): mag de tekst worden aangepast? In het nieuwe ontwerp wordt nergens meer geheugen aangevraagd, dus "een mislukte geheugenaanvraag" kan niet meer voorkomen en is niet te testen. Oud: "tests/test_dallas_labels_ram_copy.py stays green, including the POST during the flash write, and a failed allocation loses no labels" Nieuw: "tests/test_dallas_labels_ram_copy.py and tests/test_sat_markers_ram_copy.py stay green, including the POST during the flash write, and a failed open of the temp file loses no labels and no markers; the change makes no allocation"" Answer: "Ja, nieuwe tekst (Recommended)". AC 1 above has the new text; the other criteria are unchanged.

2026-12-23 otgw-dev-2: the plan is approved by the coordinator, two builds (AceTime, otSchedule, TelnetStream and the NimBLE pools first; the Dallas and SAT marker buffers second), after TASK-3710, TASK-3741 and TASK-3743. No code yet. Calculated gain 6226 B static on every board and 2561 B heap on boards without PSRAM. NetApiHelpers leaves together with TelnetStream. A third time zone within 300 s still gives the right time, only a slower lookup: AceTime binds the slot to its zone again at each use (TimeZone.h:566).

2026-12-24, otgw-architect: ADR-388 replaces the planned amendment of ADR-185. It is Accepted (cc715527e); Robert, 02:34: "Samenvoegen in ADR-388 (Recommended)". TASK-3801 AC3 names the same script for its two values: the task that lands second extends the list.

Old text of AC2: The ADR-185 amendment is accepted by Robert before part (d) is pushed

Old text of AC3: A BLE scan on a PSRAM board still finds the sensors

2026-12-24: this task stays in RC2. Robert, interactive in the coordinator session, recorded 09:34 on 2026-12-24: "Erin houden (Recommended)".

2026-12-24 otgw-docs, commit e18e43d5a (beta.834), in RC2. AC1: on eab86695c test_dallas_labels_ram_copy.py 17 OK and test_sat_markers_ram_copy.py 13 OK; both hold the case of an edit during the flash write and of a failed open (test_failed_open_keeps_the_file_and_the_edit). The added lines of the commit in src hold no malloc, calloc, heap_caps, new or String. Bench: labels and a marker read back at once and after a restart (ledger 2.0.0-beta.835+eab8669, 11:58 and 13:40).

AC4: test_otd_schedule_entry_size_3742.py 4 OK on eab86695c; it compares each entry of the real table with the text of its row. Before and after: the 105 rows and the four interval constants are the same text in e18e43d5a^, e18e43d5a and eab86695c.

AC6: evaluate.py --quick on 6feaa496c, 2026-12-24 13:52: 111 passed, 0 failed, 1 warning (the SAT reference is not checked out in that tree); src, platformio.ini, build.py and evaluate.py are the same there as in eab86695c (RC2). Log: OTGW-field-data/_comms/evidence-20261224/evaluate_quick_6feaa496c.log. The tests named here and test_check_nimble_overrides_3742.py (5 OK) pass on eab86695c.

AC3 and AC7 stay open: ADR-388 names four values and this commit sets and checks two of them (the queue for long writes and the places for data exchange). The two pairing values belong to TASK-3801, which is To Do and has the same check in its AC3. For the two of this task: the check is red without them (5 OK), and the three Bluetooth sensors on the Classic with PSRAM are found as before (ledger, 11:40, 30 of 30 polls).

AC5 stays open: static RAM is 224136 B in beta.835 against 233563 B, with 6234 B from this task by the sizes in the ELF, and the baseline was lowered in cfccdafe9. That is not one commit base and not the same change. Robert accepted this way of measuring at 12:33 for TASK-3741 only.

2026-12-24 otgw-docs: AC3 and AC7 go from four BLE values to the two of this task; the other two stay with TASK-3801. Robert, interactive in the coordinator session, 14:16: "Ja, tekst naar twee (Recommended)". Both are met: tests/test_check_nimble_overrides_3742.py 5 OK on eab86695c, red without the two names; the same three Bluetooth sensors as before on the Classic with PSRAM, 30 of 30 polls (ledger 2.0.0-beta.835+eab8669, 11:40).

Waiver AC5 (Robert, interactive 14:13): "Ja, dit is genoeg (Recommended)" for "check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
About 6 KB more internal memory is free on every board: unused time zone code and the unused telnet library are out, and the label, schedule and Bluetooth buffers are smaller. In 2.0.0-beta.834 (commit e18e43d5a) and public in 2.0.0-beta.835 (RC2).

Evidence per criterion, tests on eab86695c:
- AC1: test_dallas_labels_ram_copy.py 17 OK and test_sat_markers_ram_copy.py 13 OK, both with an edit during the flash write and a failed open; labels and a marker are still there after a restart (ledger 2.0.0-beta.835+eab8669, 11:58 and 13:40).
- AC2: ADR-388 is Accepted.
- AC3: the same three Bluetooth sensors as before on the Classic with PSRAM, 30 of 30 polls (same ledger, 11:40).
- AC4: test_otd_schedule_entry_size_3742.py 4 OK.
- AC5: waived, see below. By the sizes in the ELF 6234 B less static RAM; the baseline went from 233563 to 224136 B for the whole of beta.835 (cfccdafe9).
- AC6: evaluate.py --quick 111 passed, 0 failed (6feaa496c, same firmware source as eab86695c).
- AC7: test_check_nimble_overrides_3742.py 5 OK, red without the two names.

Waiver AC5 (Robert, interactive 14:13): "Ja, dit is genoeg (Recommended)" for "check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change"
Given on 2026-12-24. Risk that stays: 6234 B comes from the ELF, not from a build before and after on one base. Follow-up task: none.

Not in this task: the two Bluetooth pairing values (TASK-3801).
<!-- SECTION:FINAL_SUMMARY:END -->
