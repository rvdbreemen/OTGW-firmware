---
id: TASK-3486
title: >-
  Start WiFi setup button (one-shot portal at next boot, credentials kept) and
  rename Reset WiFi so it says it erases (2.0.0, ADR-335 amendment)
status: To Do
assignee: []
created_date: '2026-12-16T20:27:33Z'
updated_date: '2026-12-29T19:44:19Z'
field_updated_at:
  content: '2026-12-29T19:44:19.013Z'
labels:
  - network
  - webui
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1395000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's answers of 2026-12-16 (interactive in the coordinator's CLI, relayed): milestone 2.0.0; Ethernet first at every boot on boards with Ethernet capability; the wire wins over stored WiFi; a wire loss longer than 5 s switches to WiFi when credentials are stored, and with no stored credentials opens the WiFi setup portal after 5 s (his choice 'Na 5 s de WiFi-setup-portal openen'); three ETH_DISCONNECTED events inside 30 s mark the wire unstable; automatic return to the wire after 30 s of stable link, at most one switch per 30 s; stored credentials are the only WiFi-configured test; the button 'Start WiFi setup' (one-shot, credentials kept) and a renamed erase button; a working wire never erases stored WiFi. Cable bench waived by Robert (20:57, as relayed): 'Kabel-eerst, ja, leuk, maar we hebben zelf geen bench unit met kabel. DUS push het, en vraag aan tester met kabel om test validaties.'. Design and brief: the architect's pack OTGW-architect-evidence/2026-12-16/wired-first-pack.md (local), ADR-335 in-place amendment (Proposed). Field validation row: TASK-3482.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test of the one-shot flag: set by the button, read once at the next boot, cleared when read; a boot without the flag takes the normal path; a forced portal with the flag and a working wire still opens the portal (a forced portal beats the wire).
- [ ] #2 A REST endpoint (name chosen by the implementer, documented in docs/api/openapi.yaml) sets the flag and restarts; the button 'Start WiFi setup' is in Advanced; the web UI test (one file at a time) covers it in the base language; the language packs get the new keys (translate_webui_otgw-firmware skill).
- [ ] #3 The stored credentials are kept (unlike the triple reset, networkStuff.ino:363-372): proved by a host test and on the bench by reading the settings snapshot (never print secrets); leaving the portal without saving returns the unit to its stored WiFi.
- [ ] #4 'Reset WiFi' (v2.js:7562-7568, /ResetWireless FSexplorer.ino:300 and :835-841) is renamed so that label and confirm text say it erases the stored WiFi; every caller of the erase path is named by a grep in the task notes; nothing erases credentials automatically or because a wire works.
- [ ] #5 Flag storage decided and stated with its reason in the task notes: a small LittleFS file (survives a power cycle, one write per press; the architect's recommendation) or an RTC_NOINIT field inside the ADR-239 budget.
- [ ] #6 Bench on .63 or .76: press the button, the unit restarts, the setup AP appears, credentials are still stored; ledger lines.
- [ ] #7 python evaluate.py --quick shows no new FAIL; python scripts/run_tests.py is green; the firmware commit carries its own prerelease bump.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
