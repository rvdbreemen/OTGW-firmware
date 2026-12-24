---
id: TASK-3824
title: The updater names a release candidate, for example RC2 (2.0.0-beta.835)
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-24T13:40:06Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3780000
workflow_history:
  - at: '2026-12-24T13:40:08Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session, 14:33: "De auto update functie op 2.0.0 moet nu rc2 laten zien, om te downloaden, of het beta.xxx build dat hetzelfde is, maar liever rc2"

The updater offers RC2 today under its version only. Checked 14:35: updPickNewer() of the tags beta.767, beta.813 and beta.823, run against the live release list, gives v2.0.0-beta.835; channels.json on GitHub Pages names the same version. The notice in the header (updShowNotice in data/v2.js) shows the tag and the update page (webui/update.html, ghResult and ghInstall) shows the version. Neither can show a name.
Proposed: an optional label (for example "RC2") in channels.json, written by scripts/beta_publish.py when it publishes a release candidate, and shown as text by both places. Version, tag and checks stay as they are. The header reads the GitHub release list, not channels.json, so it needs its own source for the name (the release title, or channels.json).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With a release that has the label RC2, the notice in the header and the update page both show "RC2 (2.0.0-beta.835)".
- [ ] #2 Without a label both show the version as today, and older firmware still accepts the channels.json that has a label (test with the update page of beta.835).
- [ ] #3 The label is checked (short, letters and digits) and written as text, never as HTML.
- [ ] #4 The publish script writes the label for a release candidate and removes it at the next beta without one.
<!-- AC:END -->
