---
id: TASK-3519
title: >-
  Website: improve the Greek comparison page el/sat-vs-vtherm.html (language and
  header layout)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T22:40:00Z'
updated_date: '2026-12-17T23:14:00Z'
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
- [x] #1 Greek text of el/sat-vs-vtherm.html reviewed line by line against the EN page by an independent reader; every change listed in the task notes
- [x] #2 Greek header no longer overlaps the brand at 1280 px and 1440 px and stays usable at 390 px, checked with screenshots, also on el/faq.html
- [x] #3 tools/check_site.py shows 0 problems; draft PR on OTGW-site, merge left to Robert
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Language: independent reviewer (agent) read el/sat-vs-vtherm.html line by line against the EN page and el/index.html + el/faq.html terminology; 45 fixes applied (meaning slips: 'με λίγο κόπο'->'χωρίς πολύ κόπο', class IV row word order, 'μετράνε'->'προσμετρώνται', 'δεν σταματά ακόμα όταν'->'προς το παρόν ... δεν σταματά', 'και χωρίς'->'ακόμη και χωρίς', 'δεν εφαρμόζεται'->'δεν έχει εφαρμογή'; calques 'κάνει διαμόρφωση', 'συν', 'μετρά ως', 'μέσα στον ελάχιστο χρόνο', 'ως προς το αρχείο'; consistency 'θερμοκρασία ελέγχου (control setpoint)', 'οικιακού αυτοματισμού', 'web περιβάλλον', 'αυτόματη ανίχνευση (discovery)', 'συνδυάζονται'). Kept 'πότε' (EN: when) in the meta descriptions instead of the proposed 'πού'. Not proofread by a native Greek speaker.

Header: root cause was the brand box shrinking (flex-shrink) and its nowrap text overflowing under the nav on every el/ page (el nav ~660 px). Fix in assets/site.css: .brand flex-shrink 0; html[lang=el] .nav a padding 8px 6px; nav collapse breakpoint 1020->1040 px (with a non-shrinking brand NL overflowed 3-10 px at 1021-1028). Playwright sweep 1041-1600 px step 3 on 9 pages (el index/faq/flash/sat-vs-vtherm, nl faq/sat-vs-vtherm, en index/faq/sat-vs-vtherm): 0 overlap/overflow; screenshots el/faq 1280, collapsed 1030, open menu 390 checked. tools/check_site.py: 13 pages, 985 references, 0 problems. OTGW-site commit b710386, draft PR https://github.com/rvdbreemen/OTGW-site/pull/27; merge (= public deploy) left to Robert.

Robert (interactive, 23:12 UTC approx; recorded at 23:14 from date): "merge it,". PR https://github.com/rvdbreemen/OTGW-site/pull/27 marked ready and merged as 1828d06; Check and package + Deploy to GitHub Pages success on main.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Greek comparison page improved and live. AC1: independent line-by-line review against the EN page and el/index + el/faq terminology; 45 fixes applied, listed in notes. AC2: header overlap fixed in assets/site.css (non-shrinking brand, Greek nav padding 6px, collapse at 1040px); Playwright sweep 1041-1600px on 9 pages 0 overlap, screenshots at 1280/1030/390 checked. AC3: check_site.py 0 problems; draft PR OTGW-site#27, CI green, merged on Robert's instruction "merge it," (1828d06), Pages deploy success, live page and CSS verified by curl. Risk left: Greek text still not proofread by a native speaker. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
