---
id: TASK-3511
title: >-
  Website: separate page 'SAT in OTGW firmware vs Versatile Thermostat' on
  OTGW-site, judged as thermostats
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-17T17:48:00Z'
updated_date: '2026-12-17T18:32:00Z'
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
- [x] #1 Page in the site repo, passes tools/check_site.py, packaged by .github/workflows/pages.yml and listed in sitemap.xml
- [x] #2 Every claim about Alex's SAT 5.1.0 opened and challenged by a second reader; result in the task notes
- [x] #3 Pull request on OTGW-site opened as draft; merge to main (= public deploy) left to Robert
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Page sat-vs-vtherm.html on OTGW-site branch claude/sat-vs-vtherm-page (e812aa8), draft PR https://github.com/rvdbreemen/OTGW-site/pull/26. tools/check_site.py: 11 pages, 874 references, 0 problems; added to pages.yml cp line and sitemap.xml; screenshots light/dark/390px checked.

Second reader (independent agent, read-only, opened the sources at SAT 5.1.0 9c2fad9, VTherm c269d8a, firmware dev): 16 of 19 claims confirmed. Corrected on the page: (1) SAT 5.1.0 analyses wind but does not compensate for it (requested_setpoint in demand_control.py:308-330 has no wind term; solar gain is applied at :326-327); (2) '10 minutes between ignitions' was wrong for gas (600 s is the ignition wait and the tolerance-band off time; gas has no minimum off time, SATcontrol.ino:519-521); (3) hand-back happens on lost OT link, outdoor or flow temperature, not on a lost room temperature (SATcontrol.ino:8840-8853 heats on the curve alone). Wording also adjusted: 5.1.0 fail-safe releases the boiler on missing signals while HA runs; VTherm central-boiler activation delay mentioned; 5.1.0 pushes preset temperatures, not preset modes; class VI not for the 5.1.0 switch backend. Stays In Progress until Robert merges PR 26 (public deploy).

Hold (Robert, interactive, 18:32 UTC 2026-12-17): "Voor nu nog even niet de site publiceren. Dat houden we aan, want ik wil graag fature complete over waar het kan." PR 26 stays a draft and is not merged until the feature-parity epic has closed the gaps it can; the page tables are then updated to the new state.
<!-- SECTION:NOTES:END -->
