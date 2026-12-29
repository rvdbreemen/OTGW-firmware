---
id: TASK-3445
title: >-
  GitHub #714: support Shelly BLU H&T ZB (BTHome object IDs 0x45, 0x2E, 0x3A) as
  a direct BLE room sensor
status: In Progress
assignee: []
created_date: '2026-12-14T22:13:19Z'
updated_date: '2026-12-29T21:32:05Z'
field_updated_at:
  status: '2026-12-29T19:50:37.512Z'
  content: '2026-12-29T21:32:05.882Z'
labels:
  - github
milestone: 2.1.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/issues/714
priority: medium
ordinal: 1372000
workflow_history:
  - at: '2026-12-29T19:50:31Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-29T19:50:37Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
https://github.com/rvdbreemen/OTGW-firmware/issues/714 by jgorissen (2026-12-12). Feature request: use a Shelly BLU H&T ZB as a direct BLE room temperature sensor so SAT does not depend on Home Assistant, MQTT or the network. parseBLEBTHomeFormat() (SATble.ino) does not know the Shelly object IDs 0x45 temperature (s16, 0.1), 0x2E humidity (u8), 0x3A button event (u8), and it stops parsing the advertisement at the first unsupported object ID (Shelly sends humidity before temperature). A tester request: labelled needs-maintainer-ok until Robert releases it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert decides whether the Shelly BLU H&T ZB support is released for 2.0.0 or later (label removed or a go in the session).
- [x] #2 If released: the BTHome parser accepts 0x45, 0x2E and 0x3A and continues past unknown object IDs instead of stopping, with a host test on a captured Shelly advertisement.
- [ ] #3 If released: verified on a bench unit with the sensor in range, and the issue gets a reply with the outcome.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, 2026-12-14 (session): "parkeer #714 in 2.1.0". Decision recorded: Shelly BLU H&T ZB support is not released for 2.0.0 and moves to milestone 2.1.0; the needs-maintainer-ok label is removed. No code changed.

Robert, interactive 09:16 UTC 2026-12-19: "2. A" — stays parked for 2.1.0. Fix outline for later (checked on origin/dev d473acf8): parseBLEBTHomeFormat() in SATble.ino returns at the first unknown object ID (default: case, 'we cannot determine its length'). BTHome v2 object lengths are fixed per ID (bthome.io/format), so a PROGMEM length table per object ID lets the parser skip unknown objects instead of stopping. Add 0x45 temperature s16 x0.1, 0x2E humidity u8 x1, 0x3A button u8 (ignored). Shelly sends humidity before temperature, which is why temperature never arrives today. Host test with a captured Shelly advertisement. Note: Shelly reports 1 decimal; Sergeant D (issue comment 2026-12-13) notes SAT works better with 2.

2026-12-29 2.0.1 triage (Robert's order: start 2.0.1, pull all tasks, PRs and issues into it): GitHub issue #714 (https://github.com/rvdbreemen/OTGW-firmware/issues/714, Shelly BLU H&T ZB, BTHome v2 object IDs 0x45 temperature s16 x0.1, 0x2E humidity u8 x1, 0x3A button event u8) is pulled into milestone 2.0.1 (was 2.1.0 after Robert's 2026-12-19 'stays parked for 2.1.0'; that note is superseded by the 2026-12-29 order, AC1 still asks for his explicit go). Current code: parseBLEBTHomeFormat in SATble.ino skips unknown object IDs by objLen (default case around line 420) but does not decode 0x45, 0x2E or 0x3A, so no room temperature or humidity is read from a Shelly BLU H&T ZB.

2026-12-29 otgw-docs: SECOND quick win of the 2.0.1 execution queue (small BTHome parser change, 2 ACs).

2026-12-29 otgw-docs: fix merged to dev e053d6ad8 (beta.1047; fix(sat): BTHome parser accepts Shelly BLU H&T ZB object IDs and skips known objects, TASK-3445): SATble.ino BTHome IDs 0x45 temperature s16 x0.1, 0x2E humidity u8, 0x3A button ignored, skip table; new tests/test_bthome_shelly_3445.py red on the old code 2/2 fail -> green 2/2; evaluate.py --quick 115 passed, 0 failed. AC1 ticked (Robert's 2026-12-29 order pulls issue #714 into 2.0.1; the fix shipped there) and AC2 ticked; AC3 bench (real Shelly BLU H&T ZB on an OTGW32) stays open.

2026-12-29 otgw-docs: dev tip for the 2.0.1 build is e053d6ad8 (beta.1047). GitHub issue #714 stays open until the bench/field signal after the 2.0.1 release (AC3).

2026-12-29 otgw-docs: Robert decided (DM 2026-12-29 ~23:05 CET), verbatim: "shelly moet naar 2.1.0". TASK-3445 (Shelly BLU H&T ZB BTHome IDs, GH #714) moved from milestone 2.0.1 to 2.1.0. Fix commit e053d6ad8 is reverted on dev for the 2.0.1 release by the coordinator's revert + version commit 2.0.1-beta.1 (the fix stays recoverable in history for 2.1.0). Issue #714 stays OPEN; a comment can say the support is planned for 2.1.0 with no date promise (posted by the coordinator/BlueFlame, docs do not post). 2.0.1 assessment is now a pure patch (bugfixes/tooling + UI card change 3940, no new feature, no breaking changes).
<!-- SECTION:NOTES:END -->
