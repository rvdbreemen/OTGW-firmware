---
id: TASK-3231
title: >-
  Land ADR-301 static recursive mutex patch for ESPAsyncWebServer and the wsgate
  switch on dev (lane/ws-mutex-static)
status: To Do
assignee: []
created_date: '2026-12-03T19:10:00Z'
labels:
  - firmware
  - websocket
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1232000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert: keep lane. ADR-301 (Accepted 2026-11-27) is not implemented on origin/dev: no scripts/espasyncws_patch.py, no scripts/patches/espasyncwebserver-3.11.2-static-mutex.patch, no tests/test_espasyncws_mutex_patch.py, no wsgate/bWsGate in src or tests; dev has only the AsyncTCP patch (scripts/asynctcp_patch.py, scripts/patch_pio_libs.py, ADR-232). Nothing replaced it. Work is on lane/ws-mutex-static (wt-d3-wsmx): b56fd1291 ADR-301 static recursive mutex build-time patch for ESPAsyncWebServer 3.11.2 (TASK-3119, beta.457), a9ee051af wsgate prerelease RAM switch (beta.456), merge fe4c746d2. Merge dry run against origin/dev: the only conflict outside version banners is the TASK-3119 task file. Plan: cherry-pick the two commits on origin/dev, version banners per hunk, one bump, host test red on origin/dev and green after, evaluate --quick, build slot, bench request. Sibling of the ADR-300 REST landing task (TASK-3230): separate cause, separate build and bench. Lane A (abort of a refused /ws handshake) is already on dev in gated form (2ff191c2e); not part of this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 b56fd1291 and a9ee051af land on origin/dev as a clean series; scripts/espasyncws_patch.py and the .patch are applied by patch_pio_libs.py
- [ ] #2 tests/test_espasyncws_mutex_patch.py red on origin/dev and green after; python evaluate.py --quick no new FAIL; one prerelease bump via bin/bump-prerelease.sh
- [ ] #3 esp32-combo build from the pushed HEAD and a bench run by the bench-tester: the /ws client mutex cannot fail to be created under a floor heap (wsgate arm vs patched), githash reported
<!-- AC:END -->
