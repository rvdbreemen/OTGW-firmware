---
id: TASK-3228
title: >-
  CI: PlatformIO firmware build is red since 2 Dec, build.yml does not install
  requirements-build.txt (rcssmin, rjsmin) for the pio pre-script
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T18:30:00Z'
updated_date: '2026-12-03T18:53:00Z'
labels:
  - ci
  - build
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1230000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub workflow 'PlatformIO firmware build' (.github/workflows/build.yml) is red on every non-docs push to dev since the 2 Dec 2026 merge that brought 7b8989243 (TASK-2980, minify inline JS and CSS of the update pages) onto dev (7b8989243 is not an ancestor of the last green ea6f458ef, it is an ancestor of 484f1d5a0). Run 47172138333, step Build, 8 s: ModuleNotFoundError: No module named 'rcssmin' at scripts/platformio_webui.py:18 -> webui_pages.write_update_header -> minify_inline (scripts/webui_pages.py:161 import rcssmin / rjsmin). The job installs only 'python -m pip install platformio'; requirements-build.txt (rjsmin==1.3.0, rcssmin==1.3.0) is never installed. Other workflows checked: evaluate.yml runs python evaluate.py with no pip dependency (green), webui-chrome-leak.yml is node only, adr-governance.yml runs stdlib scripts, dependency-scan.yml installs platformio but only runs pio pkg outdated/list with || true (does not run the extra_scripts). Fix: install requirements-build.txt in the Install PlatformIO step of build.yml, versions stay pinned.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 build.yml installs requirements-build.txt next to platformio (same step, versions stay pinned)
- [x] #2 Red/green in a clean venv with only platformio installed: the pre-script import (scripts/platformio_webui.py) fails with ModuleNotFoundError under the old install step and passes under the new one
- [x] #3 The GitHub run of the fix commit for 'PlatformIO firmware build' is green (run id in the notes); the latest 'ADR governance' run on dev is green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 19:4x otgw-dev. Root cause (FACT): scripts/platformio_webui.py:18 -> webui_pages.write_update_header -> progmem_header (webui_pages.py:186) -> minify_inline (webui_pages.py:161: import rcssmin, import rjsmin). 7b8989243 (TASK-2980, 21 Nov) is not an ancestor of the last green ea6f458ef and is an ancestor of 484f1d5a0: it reached dev with the 2 Dec merge, which is why the workflow stayed green from 21 Nov to 2 Dec. The job ran only 'pip install platformio'; platformio 6.2.0 does not bring rcssmin or rjsmin (pip list in the clean venv). Red/green in a clean venv (python -m venv, only platformio installed), the same call the pre-script makes, python -I: OLD step -> ModuleNotFoundError: No module named 'rcssmin' at webui_pages.py:161, rc 1. NEW step (pip install -r requirements-build.txt) -> rcssmin 1.3.0 and rjsmin 1.3.0 installed, the call returns 'changed', rc 0. Other workflows checked (git show origin/dev:.github/workflows/*.yml): evaluate.yml runs python evaluate.py with no pip dependency (green on every push), webui-chrome-leak.yml is node only, adr-governance.yml runs stdlib scripts, dependency-scan.yml installs platformio but only runs pio pkg outdated/list with || true, which does not run extra_scripts: no gap there. python evaluate.py --quick: 0 failed. NOT part of this task: ADR governance is still red on origin/dev 2577d3b9f (python scripts/adr_governance.py index-check: ADR-317 (Proposed) is MISSING from docs/adr/README.md; lint --strict clean); reported to the coordinator.

2026-12-03 19:5x GitHub evidence. Fix commit f7d7b6c2f: run 47175503062 'PlatformIO firmware build' completed success (job pio run -e esp32-combo; steps Install PlatformIO, Build, Upload firmware artefact all success); evaluate.py CI gates 47175502955 success. ADR governance had a second, separate cause: docs/adr/README.md lacked the ADR-317 list bullet (python scripts/adr_governance.py index-check: FAIL ADR-317 (Proposed) is MISSING; the table row at the bottom existed, the bullet did not). Commit 5adcd17b1 adds the bullet after ADR-316 and an Amended-by-ADR-317 line under ADR-299; before the push index-check 0 fail, lint --strict 0 fail, tests/test_adr_governance.py 17 OK, tests/test_docs_no_em_dash.py OK. GitHub: run 47176724854 'ADR governance' on 5adcd17b1 completed success, and run 47177933534 on the later commit 6733a40a5 success. The earlier red runs: 47170925935 (392e367fd, ADR governance), 47172138333 and 47173722767 (PlatformIO firmware build). The coordinator's earlier statement 'ADR governance already fixed' was wrong and was corrected by him.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: .github/workflows/build.yml Install PlatformIO step runs pip install -r requirements-build.txt (rjsmin 1.3.0, rcssmin 1.3.0, pinned), commit f7d7b6c2f. AC2: clean venv with only platformio 6.2.0, the pre-script call (webui_pages.write_update_header, python -I): old step ModuleNotFoundError rcssmin at webui_pages.py:161 rc 1, new step rc 0. AC3: GitHub run 47175503062 (PlatformIO firmware build, f7d7b6c2f) success; ADR governance run 47176724854 (5adcd17b1) success and 47177933534 (6733a40a5) success, after the ADR-317 README bullet. Root cause of the date: 7b8989243 (TASK-2980) reached dev with the 2 Dec merge, it is not an ancestor of the last green ea6f458ef. NOT verified: the release/** and PR-trigger paths of build.yml (only the push-to-dev trigger ran), dependency-scan.yml (judged by reading: pio pkg list does not run extra_scripts; not run), CodeQL result of the fix commit (running when last looked, success on the later commits). Nothing in src/ or any firmware behaviour changed.
<!-- SECTION:FINAL_SUMMARY:END -->
