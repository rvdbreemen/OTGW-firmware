---
id: TASK-4024
title: 'SAT page: texts from sat/status follow the language at once'
status: To Do
assignee:
  - '@claude-webui'
created_date: '2027-01-01 06:09'
updated_date: '2027-01-01T06:42:00Z'
labels:
  - webui
milestone: 2.0.5
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 06:09: i18nRerender() translates fixed texts but does not redraw sat/status values (e.g. row '19.2 deg C, target 21.0 deg C, active' stays English until the next 5 s refresh). Pre-existing since 2.0.0, probably since remote language packs 2.0.2. Evidence: sat-zones-status-3019 1/4 red (NL 375 px) on 00586fc44; no 2.0.4 regression; not blocking 2.0.4 (decision). Milestone 2.0.5; owner Claude-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a language change, sat/status values on the SAT page are in the new language at once; a test is red on the old code.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 06:22 OMP-Coordinator: also Advanced > Debug values/list (wifi-stored-3791 4/6 nl/de/el/it; same cause: drawn once, not in i18nRerender; pre-existing 2.0.0-2.0.3; labels only; a later language pack leaves the list English until the tab is reopened). Same fix: values/list in i18nRerender(). 2.0.4 not held for this (test/harness or pre-existing labels-only, 2.0.5).

2027-01-01 06:41 final 169 web tests (00586fc44): 167/169 green, 2 red from TASK-4024 (sat-zones-status-3019, wifi-stored-3791); proven on 2.0.4 and v2.0.3: SAT zones row English 0.3-4.3 s while the language pack loads (both versions); Advanced > Debug still English after 15 s when the pack arrives late, Dutch after reopening the tab. Fix: check every place that is drawn once; values/list in i18nRerender(). Not verified: real gateway, other browsers.
<!-- SECTION:NOTES:END -->
