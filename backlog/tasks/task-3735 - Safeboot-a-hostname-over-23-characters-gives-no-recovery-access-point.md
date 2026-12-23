---
id: TASK-3735
title: 'Safeboot: a hostname over 23 characters gives no recovery access point'
status: To Do
assignee: []
created_date: '2026-12-23T10:49:41Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 3702000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
safeboot/src/main.cpp:206-208 makes the access point name as "<hostname>-safeboot" without a length limit; the hostname buffer holds 40 characters (main.cpp:36). A Wi-Fi name holds at most 32 characters and "-safeboot" takes 9. Read in the code, not reproduced. The repair needs a new safeboot image.
Start after RC1. Robert, interactive 2026-12-23 11:42: "Lange naam, geen noodnetwerk (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test on the real code is red on the old safeboot and green on the fix: the access point name never exceeds 32 characters, for a 40 character hostname too
- [ ] #2 Bench: a unit with a long hostname and no saved Wi-Fi opens the safeboot access point
<!-- AC:END -->
