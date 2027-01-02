---
id: TASK-4056
title: >-
  DHW water total starts again at zero when the filesystem mounts late in the
  boot
status: In Progress
assignee:
  - '@claude-dev-22'
created_date: '2027-01-02T00:09:00Z'
updated_date: '2027-01-02T07:56:33Z'
field_updated_at:
  status: '2027-01-02T07:51:04.692Z'
  content: '2027-01-02T07:56:33.180Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
workflow_history:
  - at: '2027-01-02T07:51:04Z'
    from: To Do
    status: In Progress
  - at: '2027-01-02T07:56:33Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
loadDHWWaterMeter() skips the load when LittleFS is not mounted. When a later step of the same boot mounts it, the next save writes /dhw_water.json from RAM and the old total is lost. Found by reading the code in the review of TASK-4019; a late mount was never seen on a real unit. Scope narrowed (OMP-Coordinator 2027-01-02 02:05): the water total only (dhwWaterMeter.ino + MQTT.md + CHANGELOG + new test). The SAT part is investigation and risk only in the notes (trace _evidence/task-4056/sat-trace.md). Owner @claude-dev-22; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real dhwWaterMeter.ino: after a late mount the old total is kept (red on the old code, green with the fix).
- [ ] #2 An ordinary restart on a bench unit keeps the total.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 02:05 scope narrowed to the water total (dhwWaterMeter.ino + MQTT.md + CHANGELOG + new test); SAT part = investigation + risk in notes only (trace _evidence/task-4056/sat-trace.md).

2027-01-02 02:15 numbers update: 6/9 red, 9/9 green, 9/9 mutants; the exists() part removed from the scope (moved to TASK-4064).

2027-01-02 fix: the file counts as unread until it was read once. Before every write (60 s save, restart flush, reset) the gateway reads it first and adds the litres counted since the boot; until then it writes nothing and publishes no total. Only dhwWaterMeter.ino changes.

Evidence on e4cdc32d0: tests/test_dhw_water_total_late_mount_4056.py 6 of 9 red on the old code, 9 of 9 green with the fix, 9 of 9 mutants caught. test/host/test_dhw_water_meter.py did not compile with the new helper; its slice list and boot helpers are updated in the same commit (51 mutants caught). evaluate.py --quick: see the commit message. Second reading by Claude-architect2: agreed, before the harness change.

Not proven: no build yet, no run on a unit, no full test row. A real late mount was never seen on a unit; the bench check is an ordinary restart (agreed with OMP-Coordinator).

SAT, research only, no code change (read in the code, not run): with a mount that fails at readSettings() SAT starts switched off, and no periodic save, restart save or tuner path writes by itself. Risk that stays: when the mount comes after initSAT(), a command from outside over REST or MQTT (SAT on or off, flush, preset, a new marker) can overwrite the energy total, the PID state, the preset or the markers in that boot. Saving settings in the web UI is refused in such a boot (TASK-4019). Decision OMP-Coordinator 2027-01-02 03:04: no SAT code in this task.

Other files that are read once at start-up, and a file that is there but does not open: TASK-4064.
<!-- SECTION:NOTES:END -->
