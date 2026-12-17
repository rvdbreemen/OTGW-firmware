---
id: TASK-3491
title: >-
  check_pages_release.py: accept the binary-marker SHA256SUMS format (<hash>
  *<name>) written by sha256sum
status: To Do
assignee: []
created_date: '2026-12-17T00:13:24Z'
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
- [ ] #1 Parser strips one optional leading '*' from the name
- [ ] #2 Host test red on '<hash> *<name>' with the old parser and green on both '<hash> *<name>' and '<hash>  <name>'
- [ ] #3 docs/guides or the beta-release-2x skill states the manual path must write two spaces
<!-- AC:END -->
