---
id: TASK-3192
title: >-
  Telemetry flip review S6-S9: refresh heap gate, host override flag, opt-in
  mailbox, AceTime on loop task (S7 = ADR-263 decision)
status: To Do
assignee: []
created_date: '2026-12-02T08:25:00Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1220000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review S6, S8, S9 fixed in 712fdfbfc; S7 is an ADR-263 decision (global mbedTLS allocator also serves the WiFi supplicant).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 heap_gate, host_fixed, acetime_loop, races, optin_state tests OK; S7 decision recorded by Robert or the architect
<!-- AC:END -->

2026-12-02 12:4x consent text for the first beta (UX review by otgw-ux-designer, approved by the coordinator 12:33/12:34): TEL_PARAS order swap (masked before kept), dlg_masked last sentence now "pseudonymous, not anonymous", dlg_choice says sent data stays until deleted after 30 days or on request (7 days). The sentence "we may ask again after a firmware update" is removed: the code rule (RemoteTelemetryPolicy.h askNow) is: No in the dialog is final, a switch-off in Settings is asked once more when the release string differs; it is NOT "only when the consent text changes". Checked: retention hook on the NAS runs hourly (last 11:17Z, deleted 0, nothing older than 30 d exists yet, so the deletion itself is not seen live); tests/test_remote_telemetry_consent_scrub_drift.py 4 OK, tests/webui/remote-telemetry-optin.test.mjs 16 pass. CONSENT_VER_CURRENT unchanged. Not verified: rendering in a browser, contrast, 7-day delete in practice.
