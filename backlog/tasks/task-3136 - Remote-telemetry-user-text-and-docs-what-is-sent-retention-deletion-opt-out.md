---
id: TASK-3136
title: >-
  Remote telemetry: user text and docs (what is sent, retention, deletion,
  opt-out)
status: In Progress
assignee:
  - '@otgw-docs'
created_date: '2026-11-27T19:04:00Z'
updated_date: '2026-12-06T22:35:11Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1187000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's order (relayed by the coordinator 2026-11-27 19:5x): remote telemetry in the next beta (target Sat 28 Nov 20:00), opt-in, off by default, PSRAM boards only, experimental. Governing: ADR-218 (outbound TLS, PSRAM only), ADR-263 (PSRAM buffers), ADR-268 (one recorder, diagRec retired), ADR-299 (opt-in ask), and the new remote telemetry data-contract ADR (Proposed, otgw-architect, tonight). Existing work on lane-poc-merge: TASK-2937, 2984, 3001, 3010, 3026, 3092. Owner: otgw-docs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A docs page in plain words: what is collected, what never, where it is stored (EU, self-hosted), 30 days retention, how to delete and opt out, experimental, PSRAM boards only
- [ ] #2 Release notes line for the beta; consent dialog links to the page; tests/test_docs_no_em_dash.py green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 18:50 otgw-docs: guide, FAQ and register are on origin/dev (beta.522); updated for the post-beta.522 no-PSRAM card (38b269b9f) and a Proposed-ADR section (ADR-315, ADR-317; not in code). AC1 met (guide). AC2 open: release notes line exists in beta.522; the consent dialog does not link to the guide (no reference in v2.js), that is a web UI change for otgw-ux-designer, not docs.

2026-12-05 08:0x otgw-docs (coordinator dispatch 07:56): guide refreshed against origin/dev 91531a831: v2.js, restAPI.ino and OTGW-Core.ino line refs moved to the new tip (RemoteTelemetry*.h, localRecording.h and tools/remote-telemetry unchanged since beta.522 except the banner); new section 'What can still be in the data' (ADR-312 condition 3 whitelist = TASK-3280 To Do; ADR-326 answer residual on both boards; OT-Direct echo and ring-full lines unmuted on dev, OTDirect.ino:1024 and OTGW-Core.ino:4572, TASK-3210 To Do); FAQ entry; field-list EV_BRIDGE_IN row corrected as ADR-326 demands. tests/test_docs_no_em_dash.py OK. No AC ticked: AC1 lacks 'EU' in the storage sentence (the guide says a NAS at the maintainer's home) and I did not check the live server; AC2 still needs the consent dialog link (web UI, otgw-ux-designer) and a release-notes line for the beta that ships this.

2026-12-06 23:4x otgw-docs, for AC2 (consent dialog link), coordinator order 23:31. The page exists: docs/guides/remote-telemetry.md on origin/dev, heading '## What is sent' (line 19, anchor #what-is-sent). It is not on origin/main (main is the 1.x line), so the link must point at dev: https://github.com/rvdbreemen/OTGW-firmware/blob/dev/docs/guides/remote-telemetry.md#what-is-sent. v2.js has no link to this page today (git grep for remote-telemetry.md and blob/dev in v2.js and v2.html finds none; v2.js:9784 UPD_PAGE shows the existing github.com release-link style). Ask for otgw-webui: add the link to the consent dialog and to the settings section 'What is sent' text (v2.js:10074), opening in a new tab with rel noopener; the text version stays 1 (RTEL_CONSENT_VERSION, v2.js:10077) because only a link is added, not consent wording (otgw-webui to confirm that reading). Docs side is done; AC2 closes when the link is on dev and a screenshot with synthetic data shows it.
<!-- SECTION:NOTES:END -->
