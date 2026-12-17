---
id: TASK-3519
title: >-
  Website: improve the Greek comparison page el/sat-vs-vtherm.html (language and
  header layout)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-17T22:40:00Z'
updated_date: '2026-12-17T22:40:00Z'
labels:
  - website
  - docs
  - sat
dependencies: []
priority: medium
ordinal: 1442000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3511. Robert, 2026-12-17: "Verbeter de Griekse versie." The Greek page on OTGW-site was translated and reviewed by an agent only. Improve the Greek text (terminology, natural phrasing, consistency with the other el/ pages) and fix the header overlap of the Greek navigation with the brand at about 1280 px, which also shows on el/faq.html.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Greek text of el/sat-vs-vtherm.html reviewed line by line against the EN page by an independent reader; every change listed in the task notes
- [ ] #2 Greek header no longer overlaps the brand at 1280 px and 1440 px and stays usable at 390 px, checked with screenshots, also on el/faq.html
- [ ] #3 tools/check_site.py shows 0 problems; draft PR on OTGW-site, merge left to Robert
<!-- AC:END -->
