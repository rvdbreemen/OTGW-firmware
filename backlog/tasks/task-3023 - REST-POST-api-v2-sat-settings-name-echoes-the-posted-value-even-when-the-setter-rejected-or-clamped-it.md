---
id: TASK-3023
title: >-
  REST POST /api/v2/sat/settings/<name> echoes the posted value even when the
  setter rejected or clamped it
status: In Progress
assignee:
  - '@claude-dev-2'
created_date: '2026-11-21T19:21:00Z'
updated_date: '2026-12-31T07:46:00Z'
labels:
  - rest
  - sat
milestone: m-4
dependencies: []
priority: low
ordinal: 1137000
field_updated_at:
  content: '2026-12-29T20:11:14.561Z'
workflow_history:
  - at: '2026-12-28T21:30:55Z'
    checked: {ac: [1, 2, 3]}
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
- [ ] #4 Fix: POST /api/v2/sat/settings returns the value the setting holds after updateSetting() (read back) for a rejected or clamped value, or a 4xx when the value was rejected; no echo of the posted value.
- [ ] #5 Host or REST contract test red on the old code and green on the fix: a rejected value (room_source=foo) and a clamped value (cycles_per_hour out of range) reply with the stored value or a 4xx.
- [ ] #6 Web UI callers checked for reliance on the echoed value (the old AC3 follow-up).
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Facts: handleSAT() settings branch (restAPI.ino ~1660-1790) calls updateSetting(<field>, val) per name and then always replies {status:ok,setting,value:<posted val>}; updateSetting() (settingStuff.ino:939) has no return value and clamps (clampSettingFloat/constrain, ~96 SAT setters) or ignores (satRoomSourceParse keeps current) silently. Options: A) per-name read-back table (REST name -> pointer+type, about 70 rows, about 1.5 KB flash, a test that every REST name has a row); reply carries the stored value, 200 stays. B) 4xx on rejection: needs a validator per setter, duplicates updateSetting, larger and a contract change for callers. C) read back only the two named cases: inconsistent, rejected. Recommendation A, 200 with the stored value (existing callers keep working, the web UI sees what was kept), choice recorded in the AC. Verification: host test compiling the real handler slice plus table: room_source=foo -> stored thermostat, cycles_per_hour=9 -> 4, red on old code. Web UI callers (otgw-webui) checked by grep before the change. No build until a slot.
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
<!-- SECTION:NOTES:END -->
