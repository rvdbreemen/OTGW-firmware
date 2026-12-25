---
id: TASK-3824
title: The updater names a release candidate, for example RC2 (2.0.0-beta.835)
status: In Review
assignee:
  - '@otgw-webui'
created_date: '2026-12-24T13:40:06Z'
updated_date: '2026-12-25T10:28:46Z'
field_updated_at:
  status: '2026-12-25T08:53:03.524Z'
  content: '2026-12-25T10:28:46.776Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3780000
workflow_history:
  - at: '2026-12-24T13:40:08Z'
    status: To Do
  - at: '2026-12-24T22:16:15Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T08:53:03Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session, 14:33: "De auto update functie op 2.0.0 moet nu rc2 laten zien, om te downloaden, of het beta.xxx build dat hetzelfde is, maar liever rc2"

The updater offers RC2 today under its version only. Checked 14:35: updPickNewer() of the tags beta.767, beta.813 and beta.823, run against the live release list, gives v2.0.0-beta.835; channels.json on GitHub Pages names the same version. The notice in the header (updShowNotice in data/v2.js) shows the tag and the update page (webui/update.html, ghResult and ghInstall) shows the version. Neither can show a name.
Proposed: an optional label (for example "RC2") in channels.json, written by scripts/beta_publish.py when it publishes a release candidate, and shown as text by both places. Version, tag and checks stay as they are. The header reads the GitHub release list, not channels.json, so it needs its own source for the name (the release title, or channels.json).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With a release that has the label RC2, the notice in the header and the update page both show "RC2 (2.0.0-beta.835)".
- [x] #2 Without a label both show the version as today, and older firmware still accepts the channels.json that has a label (test with the update page of beta.835).
- [x] #3 The label is checked (short, letters and digits) and written as text, never as HTML.
- [x] #4 The publish script writes the label for a release candidate and removes it at the next beta without one.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24, otgw-webui, beta.867: the header notice and the update page name a release candidate, for example RC2 (2.0.0-beta.835). beta_publish.py gets --label. update-github-ui 13 of 13, update-check-github 20 of 20, test_beta_publish.py 82 OK. The update page of beta.835 accepts a labelled channels.json and shows the version without the label: 12 of 13, only the label case is red there. Results: OTGW-field-data/_builds/artifacts-b2b/tests-867/result.txt.

2026-12-25 otgw-docs, evidence from otgw-webui, on dev with beta.867 (5a890f661):
- #1 "With a release that has the label RC2": the header notice shows "New version available: RC3 (2.0.0-beta.850)" in tests/webui/update-check-github.test.mjs, 20 of 20; the update page shows "Release RC2 (2.0.0-beta.532) is available" and "Install RC2 (2.0.0-beta.532)" in tests/webui/update-github-ui.test.mjs, 13 of 13. Test versions; the form is the one in the criterion. Both cases are red on the page of RC3.
- #2 "Without a label both show the version as today": green in the same two files. The update page of beta.835 with a labelled channels.json: 12 of 13, it offers and accepts the release; only the case that wants to see the label is red there.
- #3 "The label is checked": RC with one or two digits only. "<b>RC2</b>", "RC123" and a number are not shown, in the header and on the update page.
- #4 "The publish script writes the label": test_label_is_written_and_gone_at_the_next_release_without_one (tests/test_release_manifest.py, 42 OK) and test_label_goes_to_channels_json_and_to_the_release_title (tests/test_beta_publish_pages_default.py, 18 OK). tests/test_beta_publish.py: 82 OK.

Evidence: OTGW-field-data/_builds/artifacts-b2b/tests-867/result.txt, old835-3824-page.log, shot-3824-update-rc.png

Not verified: a real publication with --label. The first one is RC3.

2026-12-25: public in 2.0.0-beta.883 (release commit 8b68c09f1, published 11:25). Change: 5a890f661, made as 2.0.0-beta.867.
<!-- SECTION:NOTES:END -->
