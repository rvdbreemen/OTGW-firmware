---
id: TASK-3137
title: 'Web UI: Remote telemetry settings card and consent dialog (ADR-299)'
status: Done
assignee:
  - '@claude'
created_date: '2026-11-27T19:07:00Z'
updated_date: '2026-12-06T22:23:12Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
ordinal: 1180000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
v2 web UI for remote telemetry (next beta, Robert 2026-11-27): consent dialog from health.remote_telemetry.ask with the approved draft-2 text, Settings > System card (switch, status, 10-char ID with copy button, consent date and release, What is sent link, deletion hint), no-PSRAM reason, English i18n keys under rtel.*. Contract: OTGW-field-data/_comms/telemetry_optin_contract.md plus poc-dev's optional keys state, last_upload_s, last_error, consent_at, consent_ver and consentVersion on the Yes POST.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The dialog opens only when ask is true, Esc and a click outside do not answer, No posts source prompt, Yes posts consentVersion
- [x] #2 Settings > System card with switch, status, ID and copy button, consent info, What is sent link; a board without PSRAM shows a disabled switch and a reason
- [x] #3 Test goes red on the old data dir and green on the new; screenshots on synthetic data in docs/evidence
- [ ] #4 Real-device check by the bench-tester after the firmware merge (field names as delivered)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
lane/ba-rt2 (on lane/telemetry-int 9fd3c6c12): one Settings > System card, wizard step and header chip use the approved draft-2 English text and the health ask field; No posts source prompt, Yes posts consentVersion 1, switch-off source settings. NL/DE/EL carry the English consent text (only English approved, ADR-302 decision 9); open item for Robert: translations. consent_ver is an integer text version (poc-dev, ADR-302). Real-device check pending (AC4).

UX review fixes (otgw-ux-designer 12 findings) done on lane/ba-rt2: no scroll jump, dialog semantics, Esc/outside click/Tab trap/focus return, question chip look, card hierarchy + Experimental badge, ISO consent date hidden when off, Copy aria-label 44 px + status region, offline chip grey, describedby on the disabled checkbox. Evidence: tests/webui/remote-telemetry-ui.test.mjs 9/9, remote-telemetry-optin 17/17 incl. popover test; 390 px question, light mode and wizard screenshots in docs/evidence/2026-11-27_webui-rtel/.

Firmware contract final (poc-dev, lane-poc-priv 9616bfc57): last_upload_s and last_error do not exist, rows removed from the card; state, consent_ver (int), consent_at as used. reset-id is POST remotetelemetryresetid (409 when on): not in the UI, no task asked for it.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: commits aae28b8f6, 4a7cf06cd, b96e2dd52 ancestors of HEAD, first tag v2.0.0-beta.522; AC1-3 ticked; AC4 real-device check is covered by TASK-3138. Commits: aae28b8f6, 4a7cf06cd, b96e2dd52. Earliest beta tag: v2.0.0-beta.522. Reason: Card and dialog merged and shipped in beta.522; the device check is tracked in TASK-3138. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: AC4 (tracked in TASK-3138).
<!-- SECTION:FINAL_SUMMARY:END -->
