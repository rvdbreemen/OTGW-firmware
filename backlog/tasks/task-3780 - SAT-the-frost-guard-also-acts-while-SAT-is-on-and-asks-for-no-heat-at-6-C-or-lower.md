---
id: TASK-3780
title: >-
  SAT: the frost guard also acts while SAT is on and asks for no heat at 6 C or
  lower
status: To Do
assignee: []
created_date: '2026-12-23T18:30:22Z'
updated_date: '2026-12-24T08:22:16Z'
field_updated_at:
  content: '2026-12-24T08:22:16.015Z'
labels:
  - firmware
  - sat
milestone: 2.0.0
dependencies: []
priority: high
type: enhancement
ordinal: 3739000
workflow_history:
  - at: '2026-12-23T18:32:13Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:18: "Ja, ook met SAT aan (Recommended)". Today the guard does nothing while SAT owns the setpoint (SATcontrol.ino:3049, :3120 at deb2301e3). Calculated by the architect, not measured: target 5 C, radiators, 0 C outside: SAT starts to heat at a room of about 0.5 C; underfloor: never. A boiler fault keeps the boiler off. Follows TASK-3772.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With SAT on, a room of 6.0 C or lower and no heat asked by SAT, the boiler gets CS=30 with CH=1 until 7.0 C; red on the old code, green on the fix
- [ ] #2 During a boiler fault stop the guard does nothing
- [ ] #3 The web page says that frost protection is on
- [ ] #4 ADR-381 is accepted by Robert, the register entry exists and Sergeant D has had the notice before the build
- [ ] #5 After a restart the frost guard sends nothing while SAT is on and keeps its 60 s silence (register entries 388 and 703). When the silence is over and the room is still 6.0 C or lower, the guard starts at its next check, within 5 s. A host test shows both for an OTGW32 without a thermostat, with the first message to the boiler later than power-on; a version that counts 60 s from power-on is red. With SAT off the guard keeps its present wait of 60 s after power-on.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24: new AC5. Robert, interactive in the coordinator session, answer received 02:31 on 2026-12-24: "Ja, eis toevoegen (Recommended)".

Today the guard counts from power-on (SATcontrol.ino:3021 and :3118 at 14946fa53) and SAT from a later moment (:4759 to :4763). That gives no conflict now, because the guard does nothing while SAT owns the setpoint (:3120). With this task the guard also acts while SAT is on, and it could then send CS=30 inside the 60 s. Found by reading, not run.
<!-- SECTION:NOTES:END -->
