---
id: TASK-3525
title: >-
  DIYLESS U4: Hardware board setting in the v2 UI with five options, banner for
  a LOLIN without a PIC, settings help and manual
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-17T21:53:46Z'
updated_date: '2026-12-22T01:52:29Z'
labels:
  - combo
  - hardware
milestone: 2.0.0
dependencies:
  - TASK-3524
priority: medium
ordinal: 1448000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-354 Decision 1 and 5 (E1): label Hardware board, options Auto, OTGW Classic (LOLIN S3 Mini), OTGW Classic (LOLIN S3 Mini Pro), OTGW32, DIYLESS shields on LOLIN S3 Mini; banner when a LOLIN runs without a PIC; EN/NL manual chapter 2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Screenshot of the setting and the banner on a bench unit; settingsHelpGz regenerated; manual updated
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented (beta.652): v2 setting renamed 'Hardware board' with five options in order Auto-detect, OTGW Classic (LOLIN S3 Mini), OTGW Classic Pro, OTGW32, DIYLESS shields on LOLIN S3 Mini; note under the row when boardmode=0, device/info reports no PIC and module_kind=flash-psram (warn styling, .cat-desc.board-banner in v2.css). i18n en/nl/de/el, settingsHelp.h boardmode help (256 chars) and settingsHelpGz.h regenerated; manual en ch02/07/08/11/12 and nl h02/07/08/11/12 updated, docs/MANUAL.md rebuilt.

Evidence this session: tests/webui/board-setting-3525.test.mjs 3/3 pass on the change, 2/3 fail against the old data dir (OTGW_DATA_DIR from git archive HEAD); node i18n/settings-help/board tests 82/82; evaluate.py --quick 0 failed (106 passed, 1 warning); ./build.sh esp32-combo SUCCESS, flash 2,312,247 / 2,424,832 B (95.4%). Synthetic screenshots only (fake device). AC#1 bench screenshot open: needs the bench-tester via the coordinator after flashing beta.652.

2026-12-17: bench run requested from the OTGW Coordinator session (beta.652, commit 68632df, local build via ./build.sh) for AC#1, together with TASK-3521 AC#1 and the TASK-3523/3524 bench checks.

2026-12-17: after the merge with dev, our TASK-3520/3521/3522 are renumbered to TASK-3528/3529/3530 and ADR-354 (DIYLESS) to ADR-357; dev created its own TASK-3520..3522 and ADR-354..356. Earlier text and commits in this task use the old ids.

otgw-webui 2026-12-19, backlog cleanup: the single AC is split: settingsHelpGz regenerated is done in TASK-3587 (commit 34792ba6b, local lane, tests/test_progmem_assets_deflated.py 4 of 4 pass); screenshot of the setting and the banner needs a Chrome slot and a bench unit view, not taken yet (webui, after slot free); the manual update belongs to otgw-docs.

2026-12-22 otgw-docs: to In Review. Code, generated help and EN/NL manual are on dev (68632df2a) and in public beta.694. Open: AC1, only the bench screenshot of Settings > System > Hardware board. The banner needs a LOLIN S3 Mini without a PIC, otherwise Robert waives that half.

2026-12-22 otgw-docs: manual corrected (ch02, ch07, ch08 EN and NL): on a LOLIN module whose PIC did not answer in Auto-detect, OT-Direct is not started and the PIC link stays open (OTGW-firmware.ino, TASK-1730 and TASK-1790 comments).
<!-- SECTION:NOTES:END -->
