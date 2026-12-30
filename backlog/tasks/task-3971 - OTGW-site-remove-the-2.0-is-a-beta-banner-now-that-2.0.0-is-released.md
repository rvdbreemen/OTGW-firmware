---
id: TASK-3971
title: 'OTGW-site: remove the ''2.0 is a beta'' banner now that 2.0.0 is released'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-30T15:53:00Z'
updated_date: '2026-12-30T16:12:00Z'
labels:
  - webui
  - docs
milestone: m-4
dependencies: []
priority: medium
field_updated_at:
  status: '2026-12-30T16:08:13.934Z'
  assignee: '2026-12-30T16:08:13.934Z'
  content: '2026-12-30T16:11:52.046Z'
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
- [x] #2 Deploy to the site happens only with Robert's explicit yes for that action.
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

2026-12-30 Claude-webui: LIVE. OMP-Coordinator reported the push to main of OTGW-site (66f8979..878f49e) at 17:09, on the words of Robert as passed on by OMP-Coordinator: "Website: Ik doe geen controle. Je mag van mij gewoon publiceren."
- Live check after the deployment: all 96 pages (24 languages x 4) equal the files of 878f49e, apart from the ?v= mark that the deployment adds to the CSS and JS address. All 24 home pages show Stable on both cards and no Beta tag; no page names 2.0.0 any more. versions.json gives 2.0.1 for the ESP32-S3 and 1.8.1 for the ESP8266.
- Not verified: the look in a browser.
- AC2 left open by me: whoever holds the message of Robert can tick it with its source.

2026-12-30 ~17:05: AC2 met with the source of Robert's words (interactive, via OMP-Coordinator): 'Website: Ik doe geen controle. Je mag van mij gewoon publiceren.' The website is live and checked (OTGW-site main 878f49e; 96 pages equal, 24 languages Stable, versions.json 2.0.1/1.8.1).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The note banner around OTGW-site/index.html:404 and the 1.x advice sentence are removed; no other occurrence; site checked locally and live (OTGW-site main 878f49e; 96 pages equal, 24 languages Stable, versions.json 2.0.1/1.8.1). Deploy done with Robert's explicit words: 'Website: Ik doe geen controle. Je mag van mij gewoon publiceren.' (interactive, 2026-12-30 ~17:05, via OMP-Coordinator).
<!-- SECTION:FINAL_SUMMARY:END -->
