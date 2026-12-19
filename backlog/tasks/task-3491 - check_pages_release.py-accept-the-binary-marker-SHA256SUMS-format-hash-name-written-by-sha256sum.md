---
id: TASK-3491
title: >-
  check_pages_release.py: accept the binary-marker SHA256SUMS format (<hash>
  *<name>) written by sha256sum
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T00:13:24Z'
updated_date: '2026-12-17T13:27:49Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1398000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
scripts/check_pages_release.py (parser around lines 157-175) splits each SHA256SUMS line on whitespace and keeps the name with its leading '*'. sha256sum's default (binary) format is '<hash> *<name>', so a hand-made file fails 'SHA256SUMS line for <zip> equals the zip sha256' although the hash is right (seen on beta.637, published by hand). beta_publish.py writes two spaces, so only the manual path hits it. No firmware change, no bump. The beta.637 asset is immutable and stays as is.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Parser strips one optional leading '*' from the name
- [x] #2 Host test red on '<hash> *<name>' with the old parser and green on both '<hash> *<name>' and '<hash>  <name>'
- [x] #3 docs/guides or the beta-release-2x skill states the manual path must write two spaces
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Fix: scripts/check_pages_release.py strips one optional leading '*' from the name in a SHA256SUMS line (binary-marker format written by plain sha256sum). Test: tests/test_check_pages_release.py::Passes::test_sums_in_binary_marker_format_pass_both_before_and_after_publication, both '<hash> *<name>' and '<hash>  <name>', before publication (--sums) and after (release asset). Red on the old parser: that test FAILED with '[FAIL] SHA256SUMS line for <zip> equals the zip sha256' (13 tests, 1 failure); green on the fix.

AC3: .claude/skills/beta-release-2x/SKILL.md states that a SHA256SUMS written by hand uses two spaces and that the check also accepts the binary marker. Green run: test_check_pages_release 13, test_beta_publish_pages 6, _default 16, _failures 17, _guards 24, test_docs_no_em_dash 2 all PASS (run_tests.py -j 1, 831.6 s); python evaluate.py --quick Health Score 100.0 percent, Failed 0. Not shown: no real manual beta publish through the fixed script, no unit run, full run_tests.py sweep not rerun after this change. Code: tooling, no beta.
<!-- SECTION:FINAL_SUMMARY:END -->
