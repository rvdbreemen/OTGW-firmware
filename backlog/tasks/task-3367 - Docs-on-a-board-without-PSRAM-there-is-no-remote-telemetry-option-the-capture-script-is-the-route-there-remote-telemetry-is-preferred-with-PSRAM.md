---
id: TASK-3367
title: >-
  Docs: on a board without PSRAM there is no remote telemetry option; the
  capture script is the route there, remote telemetry is preferred with PSRAM
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T11:52:33Z'
updated_date: '2026-12-10T11:57:53Z'
labels:
  - docs
  - remote-telemetry
dependencies: []
ordinal: 1311000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-10 (relayed by the coordinator 12:43 and 12:45): on a board without PSRAM there is no remote telemetry option; remote telemetry is the preferred way to send diagnostics when PSRAM is available (the capture script stays possible); without PSRAM the capture script is the route. Docs only: guide, FAQ, README, MANUAL, web interface chapter, API reference (409 on switching remote telemetry on), OpenAPI, CHANGELOG, beta-release-2x skill wording. No card-visibility claim until the UI task lands (Robert 12:47). Follows TASK-3350.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A block Which way to send us data is in the remote telemetry guide, FAQ, README, MANUAL and web interface chapter, and the beta-release-2x skill carries the How to report wording
- [x] #2 The HTTP 409 answer for switching remote telemetry on without PSRAM is in the API docs and OpenAPI
- [x] #3 Every claim has file:line from the current tree; no card visibility claim; no em dash; markdown links resolve; evaluate --quick shows no new FAIL
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Docs only, commit d21f389f6 (not yet pushed when written). AC1: block 'Which way to send us data' in docs/guides/remote-telemetry.md, remote-telemetry-faq.md, README.md (feature line and Community section), docs/MANUAL.md and docs/manuals/en/ch03-web-interface.md; beta-release-2x SKILL.md Phase 1 item 1 carries the How to report wording (git show --stat d21f389f6). AC2: 409 sentence in MANUAL, ch09 EN, h09 NL, api/README.md and openapi.yaml (settings POST text and 409 examples), plus recording/start refusal reason in api/README.md and openapi.yaml. AC3: each claim cites file:line opened this session (restAPI.ino:5035-5039, :4610; RemoteTelemetryDevice.h:1403; localRecording.h:34,43; v2.js:6755,6760; platform_esp32.h:430; platformio.ini:98-106); python evaluate.py --quick: 104 passed, 0 warnings, 0 failed; added lines: 0 em/en dashes, no OTGW32, no card-visibility sentence; relative links in changed md files: 0 broken. NOT verified: openapi.yaml not parsed by a validator; nothing tested on a unit; no firmware build (docs only). Left out on purpose: any sentence about whether the card is hidden (waits for the UI task, Robert 12:47); loose capture assets in releases (not verified, coordinator will say when the release step exists). Existing card sentences in remote-telemetry.md and remote-telemetry-unverified.md describe beta.584 and are unchanged.
<!-- SECTION:FINAL_SUMMARY:END -->
