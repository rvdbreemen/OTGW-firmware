---
id: TASK-3971
title: 'OTGW-site: remove the ''2.0 is a beta'' banner now that 2.0.0 is released'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-30T15:53:00Z'
updated_date: '2026-12-30T16:08:46Z'
field_updated_at:
  status: '2026-12-30T16:08:13.934Z'
  assignee: '2026-12-30T16:08:13.934Z'
  content: '2026-12-30T16:08:46.403Z'
labels:
  - webui
  - docs
milestone: m-4
dependencies: []
priority: medium
workflow_history:
  - at: '2026-12-30T16:08:13Z'
    from: To Do
    status: In Progress
  - at: '2026-12-30T16:08:46Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (screenshot 2026-12-30): the banner '2.0 is a beta until the 2.0.0 release...' on the OTGW website can go, because 2.0.0 is out. Remove in OTGW-site/index.html the note line around line 404 (p class=note with strong 2.0 is a beta until the 2.0.0 release...) and the matching 1.x advice sentence; check whether the same banner occurs elsewhere in OTGW-site (grep found only index.html) and whether CSS/links still work; check the site locally. Own repo OTGW-site; push/deploy to the site only with Robert's explicit yes (ask at deploy). Owner Claude-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The note banner around index.html:404 and its 1.x advice sentence are gone; no other occurrence remains; CSS and links still work; checked locally.
- [ ] #2 Deploy to the site happens only with Robert's explicit yes for that action.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 correction by Robert: the reason is that 2.0.1 is released and we are working on 2.0.2 (not only 2.0.0 out). The banner on OTGW-site/index.html around line 404 ('2.0 is a beta until the 2.0.0 release...') is outdated for that reason; remove the note line and the 1.x advice sentence, check whether the banner occurs elsewhere, test the site locally; deploy/push of the site only with Robert's explicit yes.

2026-12-30 17:09 Claude-webui: done locally, OTGW-site commit 878f49e on branch claude/remove-beta-banner (worktree wt-claude-site-banner, base origin/main 66f8979). Not pushed.
- The banner was on the home page of all 24 languages, not only in index.html; it is gone everywhere.
- Scope wider after the answer of Robert on Q4, passed on by OMP-Coordinator (option 2): the card of firmware 2.0 says Stable, its button says Releases, and "Which version do I need", two SAT answers in the FAQ, the source line of the SAT comparison and two workshop slides no longer call 2.0 a beta. The 23 translations lose the same words, nothing is newly translated.
- Facts checked: tags v2.0.0 (2026-12-28) and v2.0.1 (2026-12-29); docs/MANUAL.md of v2.0.1 says SAT is stable from 2.0.0; versions.json of the live site gives 2.0.1 as the release for the ESP32-S3.
- Evidence: tools/i18n.py check rc=0 (24 languages x 4 pages), tools/check_site.py rc=0 (100 pages, 14396 references, 0 problems).
- Not verified: the look in a browser, and the live site.
- Next: OMP pushes to main of OTGW-site (that deploys), then the live check for AC2.
<!-- SECTION:NOTES:END -->
