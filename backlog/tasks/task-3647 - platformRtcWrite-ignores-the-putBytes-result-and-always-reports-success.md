---
id: TASK-3647
title: platformRtcWrite ignores the putBytes result and always reports success
status: To Do
assignee: []
created_date: '2026-12-21T16:35:23Z'
updated_date: '2026-12-22T12:09:19Z'
labels:
  - bug
  - platform
  - nvs
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3637000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found while reading for TASK-3628 (otgw-dev-2, 2026-12-21, read at origin/dev adf36e195, nothing run). platformRtcWrite (src/libraries/Platform/src/platform_esp32.h:959-966) calls prefs.putBytes(key, data, len) and returns true whatever putBytes returned; only a failed prefs.begin() returns false. A full NVS partition, a write error or a short write is therefore reported as success. Callers that rely on the result: writeWifiPortalResetState (src/OTGW-firmware/OTGW-firmware.ino:74-76) returns it unchanged; its callers clearWifiPortalResetState (:78-89, called from setup at :757) and shouldForceWifiConfigPortal (:97-139, write at :136) ignore the result today, so no current caller acts on a false. The planned TASK-3628 heartbeat record would store through the same shim and must know whether its write landed. Fix: return putBytes(...) == len, keep prefs.end() on every path; check the two portal-reset callers still behave on false (no retry loop on a failing flash).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 platformRtcWrite returns false when putBytes stores fewer bytes than asked, proven by a host test that fails on the old code and passes on the fix
- [ ] #2 The portal-reset callers keep their current behaviour on a failed write (no retry loop, boot not blocked), shown by test or by a cited code read
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
