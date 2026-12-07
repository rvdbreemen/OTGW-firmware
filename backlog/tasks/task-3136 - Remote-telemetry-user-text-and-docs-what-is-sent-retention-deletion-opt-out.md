---
id: TASK-3136
title: >-
  Remote telemetry: user text and docs (what is sent, retention, deletion,
  opt-out)
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-11-27T19:04:00Z'
updated_date: '2026-12-07T04:05:36Z'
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
- [x] #1 A docs page in plain words: what is collected, what never, where it is stored (EU, self-hosted), 30 days retention, how to delete and opt out, experimental, PSRAM boards only
- [x] #2 Release notes line for the beta; consent dialog links to the page; tests/test_docs_no_em_dash.py green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 18:50 otgw-docs: guide, FAQ and register are on origin/dev (beta.522); updated for the post-beta.522 no-PSRAM card (38b269b9f) and a Proposed-ADR section (ADR-315, ADR-317; not in code). AC1 met (guide). AC2 open: release notes line exists in beta.522; the consent dialog does not link to the guide (no reference in v2.js), that is a web UI change for otgw-ux-designer, not docs.

2026-12-05 08:0x otgw-docs (coordinator dispatch 07:56): guide refreshed against origin/dev 91531a831: v2.js, restAPI.ino and OTGW-Core.ino line refs moved to the new tip (RemoteTelemetry*.h, localRecording.h and tools/remote-telemetry unchanged since beta.522 except the banner); new section 'What can still be in the data' (ADR-312 condition 3 whitelist = TASK-3280 To Do; ADR-326 answer residual on both boards; OT-Direct echo and ring-full lines unmuted on dev, OTDirect.ino:1024 and OTGW-Core.ino:4572, TASK-3210 To Do); FAQ entry; field-list EV_BRIDGE_IN row corrected as ADR-326 demands. tests/test_docs_no_em_dash.py OK. No AC ticked: AC1 lacks 'EU' in the storage sentence (the guide says a NAS at the maintainer's home) and I did not check the live server; AC2 still needs the consent dialog link (web UI, otgw-ux-designer) and a release-notes line for the beta that ships this.

2026-12-06 23:4x otgw-docs, for AC2 (consent dialog link), coordinator order 23:31. The page exists: docs/guides/remote-telemetry.md on origin/dev, heading '## What is sent' (line 19, anchor #what-is-sent). It is not on origin/main (main is the 1.x line), so the link must point at dev: https://github.com/rvdbreemen/OTGW-firmware/blob/dev/docs/guides/remote-telemetry.md#what-is-sent. v2.js has no link to this page today (git grep for remote-telemetry.md and blob/dev in v2.js and v2.html finds none; v2.js:9784 UPD_PAGE shows the existing github.com release-link style). Ask for otgw-webui: add the link to the consent dialog and to the settings section 'What is sent' text (v2.js:10074), opening in a new tab with rel noopener; the text version stays 1 (RTEL_CONSENT_VERSION, v2.js:10077) because only a link is added, not consent wording (otgw-webui to confirm that reading). Docs side is done; AC2 closes when the link is on dev and a screenshot with synthetic data shows it.

2026-12-06 otgw-webui, AC2 dialog link: showRtelConsent (Settings switch) and showRtelInfo (What is sent) end with a link #rtelGuide to https://github.com/rvdbreemen/OTGW-firmware/blob/dev/docs/guides/remote-telemetry.md (target _blank, rel noopener noreferrer, 44 px, i18n key rtel.guide_link in en nl de el; the approved consent text is untouched). Red: tests/webui/remote-telemetry-guide-link-3136.test.mjs fails 2/2 on origin/dev code ('consent dialog has the guide link'), green 2/2 after. Neighbours: remote-telemetry-ui 10/10, optin 16/16, i18n-telemetry-consent-sync 10/10, i18n-lang 6/6, i18n-no-hardcoded 3/3, card-phone-3225 6/6; python tests test_remote_telemetry_help_matches_dialog, consent_scrub_drift, settings_switch_consent, test_docs_no_em_dash 19 passed. Assets: v2.js +688 B raw +209 gz, v2.css +148 raw +23 gz. Link target branch dev is the coordinator's OK (Pages page TASK-3241 does not exist yet). Not verified: the link on a real device, release notes line (docs, beta.522).

2026-12-07 bench evidence for 560+d01b544 (otgw-bench-tester 01:29, same ledger): consent dialog (Settings switch, no write, no Yes/No click, closed with Escape, remotetelemetry true before and after) and the What is sent dialog in en/nl/de/el: last element of the dialog body is link #rtelGuide, text 'Read the full explanation (opens GitHub)' (nl/de/el localised), href .../docs/guides/remote-telemetry.md#what-is-sent, target _blank, rel noopener noreferrer; the doc exists on origin/dev. Link not clicked on device (new-tab behaviour read from target only). NOT covered by bench: the release notes line and test_docs_no_em_dash (mine: pytest em-dash green, see earlier note). Consent modal 4 px over at 320 px was the open transition: settled on device right edge 300 of 320; my headless check settled right edge 285 of 320, identical on old and new data (en/de, 320/375). Rebased as beta.562.

2026-12-07 05:1x otgw-docs, AC1 evidence (docs/guides/remote-telemetry.md on origin/dev 596cde4f5 plus this edit): collected = section 'What is sent' (OpenTherm messages, SAT lines, error and debug lines, gateway events, settings, heating times); never or masked = 'What is removed or masked' and 'What can still be in the data' (the residuals are named, not hidden); stored = 'Where it goes and how long it stays': self-hosted PocketBase on the maintainer's NAS, now with 'in the EU and self-hosted' sourced to ADR-302 point 6 (Accepted) and ADR-290; the live server was not inspected, the page says so; 30 days = same section (retention.pb.js:2-3); delete = same section (quote the gateway ID, 7 days); opt out = 'How to opt in or out'; experimental = new sentence citing the Experimental badge (v2.js:248, :10282); PSRAM only = 'Boards without PSRAM'. Check: tests/test_docs_no_em_dash.py OK (2 tests). Not verified: the physical location of the server (taken from ADR-302 point 6).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: docs/guides/remote-telemetry.md covers every item of the AC text, each claim with file:line; this session added the EU wording (ADR-302 point 6, ADR-290) and the Experimental badge sentence (v2.js:248, :10282); tests/test_docs_no_em_dash.py OK. AC2: release notes line shipped in beta.522; the consent dialog and the What is sent dialog link to the guide (otgw-webui test tests/webui/remote-telemetry-guide-link-3136.test.mjs red 2/2 on old code, green after; bench-tester 2026-12-07 01:29 checked link #rtelGuide in en nl de el on a device). Not verified: the physical server location (from ADR-302 point 6), the link click on a device. Follow-up outside this task: when TASK-3210 or TASK-3279 change the bridge echo and ring-full lines, update 'What can still be in the data' point 3 and the unverified item in the guide in the same docs slot.
<!-- SECTION:FINAL_SUMMARY:END -->
