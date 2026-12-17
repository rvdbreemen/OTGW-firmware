---
id: TASK-3511
title: >-
  Website: separate page 'SAT in OTGW firmware vs Versatile Thermostat' on
  OTGW-site, judged as thermostats
status: To Do
assignee: []
created_date: '2026-12-17T17:48:00Z'
labels:
  - website
  - docs
  - sat
dependencies: []
priority: medium
ordinal: 1416000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Item 1 of the 2026-12-17 VTherm comparison report. A standalone page on rvdbreemen/OTGW-site in the site's own style (assets/site.css, header/footer of index.html), not added to the main navigation. Content: row-by-row response to versatile-thermostat.org/en/versus/smart-autotune-thermostat (which scored SAT 4.2.1), three-way table VTherm 13.0 / Alex Wijn SAT 5.1.0 / SAT in OTGW firmware 2.0, the ErP 811/2013 control-class view, and where VTherm is the better choice. Every claimed difference with Alex's code is checked by a second reader before publishing (sat-ground-truth rule). No sales dates, prices or shops.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Page in the site repo, passes tools/check_site.py, packaged by .github/workflows/pages.yml and listed in sitemap.xml
- [ ] #2 Every claim about Alex's SAT 5.1.0 opened and challenged by a second reader; result in the task notes
- [ ] #3 Pull request on OTGW-site opened as draft; merge to main (= public deploy) left to Robert
<!-- AC:END -->
