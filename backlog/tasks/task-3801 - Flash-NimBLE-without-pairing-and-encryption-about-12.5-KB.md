---
id: TASK-3801
title: 'Flash: NimBLE without pairing and encryption, about 12.5 KB'
status: To Do
assignee: []
created_date: '2026-12-24T01:23:14Z'
updated_date: '2026-12-29T19:44:50Z'
field_updated_at:
  content: '2026-12-29T19:44:50.830Z'
labels:
  - flash-size
  - ble
milestone: 2.1.0
dependencies:
  - TASK-3797
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
  - ADR-388
priority: medium
ordinal: 3757000
workflow_history:
  - at: '2026-12-24T01:23:16Z'
    status: To Do
  - at: '2026-12-24T01:31:12Z'
    checked: {ac: [6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Item A3. The gateway only listens to BLE advertisements and never connects, so it never pairs. Define MYNEWT_VAL_BLE_SM_LEGACY and MYNEWT_VAL_BLE_SM_SC as 0 in include/sdkconfig.h. No library patch: both have a guard (esp_nimble_cfg.h:920 and :944). The CONFIG_BT_NIMBLE_SM names do not work, because nimconfig.h:280-283 always sets them to 1. Sensors that send encrypted advertisements are not affected: our own code decrypts those. ADR-185 allows only CONFIG_BT_NIMBLE names in that file, so it needs ADR-388. TASK-3742 part (d) needs the same ADR. Source: OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md. The sizes are calculated from the 777 image, nothing was built. Not before RC2 is out. Robert, interactive in the coordinator session, read back in the transcript (2026-12-24 02:05, 2026-12-24T01:05:36Z): "Ja, na RC2 in 2.0.0 (Recommended)" on the group of 20 safe items.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Size: the .ino.bin of the base commit and of this change on that same commit are built and recorded in the ledger with githash, sha256 and bytes. The difference stands next to the calculated 12,500 B. When less than half of that is found, the linker map explains why before anything lands.
- [ ] #2 The map shows bt.c.obj as the only member of libbt.a, and no ble_sm_ function from the library host except the stub code.
- [ ] #3 scripts/check_nimble_overrides.py also checks the two new values, and is red without them.
- [ ] #4 BLE scan on the bench: the same sensors as before, with at least one that sends encrypted advertisements. When the bench has none, a tester shows it.
- [ ] #5 WiFi with WPA2 connects and reconnects (it shares a cipher function with the removed code).
- [x] #6 ADR-388 is accepted by Robert before the push.
- [ ] #7 The baseline of TASK-3797 is lowered in the same change, and the removed parts are on its list of forbidden symbols.
- [ ] #8 The ledger has a soak line for the binary that lands; one soak may cover all tasks of the same train.
- [ ] #9 python evaluate.py --quick shows no new FAIL and every test that names a changed file or symbol passes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC6: ADR-388 is accepted. Robert, interactive in the coordinator session, 2026-12-24 02:16: "ADR-387 (Recommended),ADR-388 (Recommended),ADR-389 (Recommended),ADR-390 (Recommended)". Accepted on dev since 52bbcdcb4.

2026-12-24, otgw-architect: scripts/check_nimble_overrides.py (now line 323-324) also gets the four names of TASK-3742. AC3 stays as it is.

Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
