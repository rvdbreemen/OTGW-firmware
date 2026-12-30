---
id: TASK-3971
title: 'OTGW-site: remove the ''2.0 is a beta'' banner now that 2.0.0 is released'
status: To Do
assignee: []
created_date: '2026-12-30 15:53'
updated_date: '2026-12-30T15:54:00Z'
labels:
  - webui
  - docs
milestone: m-4
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (screenshot 2026-12-30): the banner '2.0 is a beta until the 2.0.0 release...' on the OTGW website can go, because 2.0.0 is out. Remove in OTGW-site/index.html the note line around line 404 (p class=note with strong 2.0 is a beta until the 2.0.0 release...) and the matching 1.x advice sentence; check whether the same banner occurs elsewhere in OTGW-site (grep found only index.html) and whether CSS/links still work; check the site locally. Own repo OTGW-site; push/deploy to the site only with Robert's explicit yes (ask at deploy). Owner Claude-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The note banner around index.html:404 and its 1.x advice sentence are gone; no other occurrence remains; CSS and links still work; checked locally.
- [ ] #2 Deploy to the site happens only with Robert's explicit yes for that action.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 correction by Robert: the reason is that 2.0.1 is released and we are working on 2.0.2 (not only 2.0.0 out). The banner on OTGW-site/index.html around line 404 ('2.0 is a beta until the 2.0.0 release...') is outdated for that reason; remove the note line and the 1.x advice sentence, check whether the banner occurs elsewhere, test the site locally; deploy/push of the site only with Robert's explicit yes.
<!-- SECTION:NOTES:END -->
