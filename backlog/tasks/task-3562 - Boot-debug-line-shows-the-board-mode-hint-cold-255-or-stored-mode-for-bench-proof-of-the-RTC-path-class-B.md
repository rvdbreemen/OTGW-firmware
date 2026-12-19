---
id: TASK-3562
title: >-
  Boot debug line shows the board-mode hint (cold 255 or stored mode) for bench
  proof of the RTC path (class B)
status: To Do
assignee: []
created_date: '2026-12-18T08:18:06Z'
labels:
  - firmware
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1461000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3537 moved the board-mode hint from NVS to an RTC_NOINIT record. The bench only saw that units boot; nothing shows whether the RTC path itself ran. Add one PSTR boot debug line after readSettings printing the hint value read at the top of setup() (255 = no record, cold boot; otherwise the stored mode) and settings.iBoardMode. Keep the early value in a static, because telnet does not exist yet at the early read. About 60 B flash, no behaviour change, own prerelease bump. AC: host test of the line format; bench-tester shows 255 after a power-on and the stored mode after a warm reboot.
<!-- SECTION:DESCRIPTION:END -->
