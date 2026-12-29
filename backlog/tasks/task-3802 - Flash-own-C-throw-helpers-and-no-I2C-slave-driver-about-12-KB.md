---
id: TASK-3802
title: 'Flash: own C++ throw helpers and no I2C slave driver, about 12 KB'
status: To Do
assignee: []
created_date: '2026-12-24T01:23:16Z'
updated_date: '2026-12-29T19:44:52Z'
field_updated_at:
  content: '2026-12-29T19:44:52.574Z'
labels:
  - flash-size
  - build
milestone: 2.1.0
dependencies:
  - TASK-3797
  - TASK-3746
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
  - ADR-387
priority: medium
ordinal: 3758000
workflow_history:
  - at: '2026-12-24T01:23:17Z'
    status: To Do
  - at: '2026-12-24T01:31:13Z'
    checked: {ac: [6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Items A4 and A7: two linked parts that the firmware never uses. Two commits. (a) Define the throw helpers of functexcept.o and system_error.o ourselves; each prints one short line and calls abort(). Keep __throw_bad_alloc and __throw_bad_array_new_length as real throws: webSocketStuff.ino:547 catches bad_alloc. The result for the user is the same, a restart; the panic text loses the name of the exception. (b) The gateway is only an I2C master. Replace the slave driver of the Arduino core by our own functions that answer "not supported". The stop function must answer ESP_OK. Do not compile Wire.cpp alone with another SOC_I2C_SUPPORT_SLAVE: that macro also changes the layout of the class in Wire.h:73-80, and our code and the display library would then see another object. Source: OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md. The sizes are calculated from the 777 image, nothing was built. Not before RC2 is out. Robert, interactive in the coordinator session, read back in the transcript (2026-12-24 02:05, 2026-12-24T01:05:36Z): "Ja, na RC2 in 2.0.0 (Recommended)" on the group of 20 safe items.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Size: the .ino.bin of the base commit and of this change on that same commit are built and recorded in the ledger with githash, sha256 and bytes. The difference stands next to the calculated 7,800 + 4,500, measured apart. For (b) the audit found between 1,650 and 5,100 B. When less than half of that is found, the linker map explains why before anything lands.
- [ ] #2 The map shows no functexcept.o, no system_error.o, and no i2c_slave function except our own.
- [ ] #3 A thrown bad_alloc in the WebSocket broadcast is still caught (test_ws_send_nothrow.py or a new test).
- [ ] #4 Host or bench test: a forced out_of_range prints our line and restarts the unit.
- [ ] #5 Bench on a Classic with S3 module and on an OTGW32: display, external watchdog at 0x26 and board detection work as before.
- [x] #6 ADR-387 is accepted by Robert before the push.
- [ ] #7 The baseline of TASK-3797 is lowered in the same change, and the removed parts are on its list of forbidden symbols.
- [ ] #8 The ledger has a soak line for the binary that lands; one soak may cover all tasks of the same train.
- [ ] #9 python evaluate.py --quick shows no new FAIL and every test that names a changed file or symbol passes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC6: ADR-387 is accepted. Robert, interactive in the coordinator session, 2026-12-24 02:16: "ADR-387 (Recommended),ADR-388 (Recommended),ADR-389 (Recommended),ADR-390 (Recommended)". Accepted on dev since 52bbcdcb4.

Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
