---
id: TASK-3314
title: 'USB-migratie: instellingen behouden zonder het IP-adres handmatig te typen'
status: To Do
assignee: []
created_date: '2026-12-07T09:07:16Z'
labels:
  - needs-maintainer-ok
milestone: 2.1.0
dependencies: []
ordinal: 1284000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester gruijter in #alpha-testing (message id 1579423251371917413), verbatim: 'Needing to manually type in the ip address if I wanted to keep settings was a hassle. Could the config not be fetched over usb?' Research and proposal only, no implementation. Robert decides. Scope: the flash_otgw --migrate --host step of the USB migration.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Research: what the current flash_otgw --migrate --host step asks for and why the IP address of the unit is needed (cite file:line in the flash tool and the firmware settings endpoint)
- [ ] #2 Proposal with pros and cons, for example reading the settings over the USB serial port, or finding the unit by mDNS, or another route; names what each route needs from the unit that already runs the old firmware
- [ ] #3 Robert decides which route (or none); no implementation before that decision
<!-- AC:END -->
