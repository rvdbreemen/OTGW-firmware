---
id: TASK-3418
title: >-
  Hardware one-click proof of Repair web files on the first published Pages
  release that contains the code
status: Done
assignee: []
created_date: '2026-12-11T14:07:27Z'
updated_date: '2026-12-24T09:16:25Z'
field_updated_at:
  content: '2026-12-24T09:16:25.657Z'
  status: '2026-12-24T09:16:25.657Z'
labels:
  - release-gate
  - webui
milestone: 2.0.0
dependencies:
  - TASK-3383
priority: medium
ordinal: 1352000
workflow_history:
  - at: '2026-12-24T09:16:24Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-24T09:16:25Z'
    from: To Do
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3383 (Repair web files on /update, ADR-341 Accepted), asked for by the coordinator on 2026-12-11 on otgw-webui's findings. A gateway page always reads the real GitHub Pages site, so a test cannot show the real read before a release that contains the repair code is published: the first release pair is the first moment it can be shown on hardware. Same pattern as TASK-3399 (real path check of the in-app flow on the first release pair). Post-publish check, no code. Evidence by otgw-bench-tester as lines in the build ledger.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Release N, a release on GitHub Pages that contains the Repair web files code of TASK-3383, is published; its tag and githash are quoted in the build ledger
- [x] #2 On a bench unit that runs release N with a deliberately old filesystem (hash-check reports match=false; the way the old web files are written is chosen by otgw-bench-tester, settings saved first), the update page shows 'Repair web files (<version>)' against the real Pages manifest, Install runs only the web-files step, and it ends with hash-check match=true and fs_hash equal to the githash of N; the status texts of the page sampled every 500 ms and a 1 Hz GET /api/v2/device/info trace are saved next to the ledger line (bench line by otgw-bench-tester)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Bench (otgw-bench-tester, 2026-12-24, .76): on 2.0.0-beta.774+32c9fd5 the web files of 767 were written on purpose (match=false). The update page offered 'Repair web files (2.0.0-beta.774)' against the real Pages manifest, sent only the web files (one POST of 655360 bytes) and ended with match=true and fs_hash 32c9fd5, 30 s after the click.

AC1 and AC2 stay open on the letter (otgw-docs, 2026-12-24): the text asks for the first release that contains the change of TASK-3383, and that was beta.694 or an earlier one, not beta.774. What the task wants to know is shown. The text needs Robert's word.

2026-12-24: AC1 has a new text, "the first" became "a". Robert, interactive in the coordinator session between 10:05 and 10:13 on 2026-12-24: "Ja, 'een release' (Recommended)". The text of AC2 did not name the first release and stays. Old text of AC1: Release N, the first release on GitHub Pages that contains the Repair web files code of TASK-3383, is published; its tag and githash are quoted in the build ledger
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
"Repair web files" was run on a real unit against the real GitHub Pages site and repairs a unit whose web files do not match its firmware. No code change in this task.

Run: otgw-bench-tester, 2026-12-24, OTGW32 without PSRAM. Ledger 2.0.0-beta.774+32c9fd5, lines 03:16 and 03:20; files in OTGW-field-data/bench-76/gh_767_774/.
AC1: N is v2.0.0-beta.774 (32c9fd5), which holds the code of TASK-3383 (e1ce26f1e) and is on GitHub Pages. The text says "a release" since today, on Robert's answer: "Ja, 'een release' (Recommended)".
AC2: the web files of 767 were written on purpose (match=false, settings saved first). The page offered "Repair web files (2.0.0-beta.774)" and sent only the web files, one POST of 655360 bytes. Done 30 s after the click, match=true, fs_hash 32c9fd5. Status texts every 500 ms: repair_texts500.jsonl; device/info once a second: repair_info1hz.jsonl.

Limits: one unit, one run. No waiver.
<!-- SECTION:FINAL_SUMMARY:END -->
