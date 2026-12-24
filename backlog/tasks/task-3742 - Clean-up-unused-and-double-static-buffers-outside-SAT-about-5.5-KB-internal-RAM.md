---
id: TASK-3742
title: >-
  Clean up unused and double static buffers outside SAT, about 5.5 KB internal
  RAM
status: To Do
assignee: []
created_date: '2026-12-23T12:52:15Z'
updated_date: '2026-12-24T08:35:36Z'
field_updated_at:
  content: '2026-12-24T08:35:36.667Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 2. All boards. (a) tzProcessor (OTGW-firmware.h:1237) is never used and the AceTime zone cache can go from 3 to 2 slots, not 1: 1176 B. (b) s_dlFlushBuf, the second Dallas label buffer: 2049 B; keep the TASK-1912 behaviour that a POST during the flash write is accepted, with a chunked write or a temporary buffer; name ADR-053 in the choice. (c) TelnetStream is linked and never used: 700 B; also in platformio.ini, build.py and the About text with its language packs. (d) NimBLE ATT prepare-write pool from 64 entries to 1: 756 B; the ADR-185 text only allows CONFIG_BT_NIMBLE macros and must be amended. (e) otSchedule: reorder the fields and use a 16 bit interval, 20 to 12 bytes per entry: 840 B. Sum 5521 B. Each part is its own commit. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. After RC1, to be finished before RC2. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 tests/test_dallas_labels_ram_copy.py and tests/test_sat_markers_ram_copy.py stay green, including the POST during the flash write, and a failed open of the temp file loses no labels and no markers; the change makes no allocation
- [x] #2 ADR-388 is accepted by Robert before part (d) is pushed
- [ ] #3 A BLE scan on a PSRAM board still finds the sensors. The four BLE values apply after a good build and a BLE scan on a board with PSRAM (ADR-388).
- [ ] #4 Schedule intervals and values are identical before and after for every otSchedule entry (host test)
- [ ] #5 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [ ] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass
- [ ] #7 scripts/check_nimble_overrides.py also checks the four names of ADR-388 and is red without them.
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
<!-- SECTION:NOTES:END -->
