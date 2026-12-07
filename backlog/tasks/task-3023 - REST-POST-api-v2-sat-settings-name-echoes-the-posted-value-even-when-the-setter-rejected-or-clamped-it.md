---
id: TASK-3023
title: >-
  REST POST /api/v2/sat/settings/<name> echoes the posted value even when the
  setter rejected or clamped it
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-21T19:21:00Z'
updated_date: '2026-12-07T00:11:29Z'
labels:
  - rest
  - sat
milestone: 2.0.0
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
- [ ] #1 The reply carries the value the setting holds after updateSetting() (read back), or a 4xx when the value was rejected; the choice is recorded
- [ ] #2 Host or REST contract test: a rejected value (room_source=foo) and a clamped value (cycles_per_hour out of range) reply with the stored value, red on the old code
- [ ] #3 Web UI callers checked for reliance on the echoed value (otgw-webui)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Facts: handleSAT() settings branch (restAPI.ino ~1660-1790) calls updateSetting(<field>, val) per name and then always replies {status:ok,setting,value:<posted val>}; updateSetting() (settingStuff.ino:939) has no return value and clamps (clampSettingFloat/constrain, ~96 SAT setters) or ignores (satRoomSourceParse keeps current) silently. Options: A) per-name read-back table (REST name -> pointer+type, about 70 rows, about 1.5 KB flash, a test that every REST name has a row); reply carries the stored value, 200 stays. B) 4xx on rejection: needs a validator per setter, duplicates updateSetting, larger and a contract change for callers. C) read back only the two named cases: inconsistent, rejected. Recommendation A, 200 with the stored value (existing callers keep working, the web UI sees what was kept), choice recorded in the AC. Verification: host test compiling the real handler slice plus table: room_source=foo -> stored thermostat, cycles_per_hour=9 -> 4, red on old code. Web UI callers (otgw-webui) checked by grep before the change. No build until a slot.
<!-- SECTION:PLAN:END -->
