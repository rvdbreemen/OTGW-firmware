---
id: TASK-3287
title: >-
  satsimulation still writable via generic POST /api/v2/settings without the
  boiler-present 409
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-05T11:49:00Z'
updated_date: '2026-12-22T12:00:03Z'
labels:
  - should-have
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1262000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: otgw-architect review of 7db1bc9ab (TASK-3284), relayed by the coordinator 12:48. FACTS (read on origin/dev by otgw-docs): src/OTGW-firmware/restAPI.ino:4903 keeps satsimulation in the generic POST whitelist; the guarded route is restAPI.ino:1758-1765 (answers HTTP 409 'simulation unavailable: boiler hardware detected' when a boiler is present). CORRECTION to the premise 'unguarded': the setter chokepoint settingStuff.ino:1341-1355 (SATsimulation) already refuses to enable simulation while satBoilerHardwarePresent() is true, for every writer, and sets bSimulation=false. So through the generic route the value is NOT set while a boiler is present; what is missing is the clear client error: the generic POST most likely answers success while the setting stays false (not run on a device; to be shown by the test). The UI no longer uses the generic path once TASK-3284 lands, so the remaining second writer is for scripts and old UI builds. Owner otgw-dev. Nobody picks this up before the coordinator's word.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Decide with evidence whether to drop satsimulation from the generic POST whitelist (restAPI.ino:4903) or give the generic route the same 409 guard as restAPI.ino:1758-1765; first check the old-UI mix: does any shipped UI (beta.558 and earlier) still post satsimulation generically; cite file:line
- [ ] #2 A host test is red on the old code (generic POST with a boiler present: show what the client gets back and the stored value) and green on the fix
- [ ] #3 The guarded route restAPI.ino:1758-1765 behaves exactly as before (409 with the same message), shown by a test
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
