---
id: TASK-3223
title: Improv Wi-Fi support (research first)
status: To Do
assignee: []
created_date: '2026-12-03T16:02:00Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1227000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tjfs asked on 30 Nov: does the firmware support the Improv Wi-Fi protocol? None today (grep of src/ finds no Improv code). Robert approved the research (DM 16:13, answer A). Research only, no firmware work in beta.522. Question to answer: should 2.x offer Improv over USB serial and/or BLE as a way to provision Wi-Fi next to the config portal?
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Research record in the task notes: Improv over USB serial and over BLE, which library options exist (licence, size, maintenance, release activity per the reuse-open-source rule), and what we would build ourselves
- [ ] #2 Flash and RAM cost in numbers: the image is at 94 percent of the app slot (2368K after TASK-3218); cost on boards with and without PSRAM
- [ ] #3 Interplay checked against the safeboot updater (ADR-191) and the Wi-Fi config portal (ADR-211): who owns Wi-Fi provisioning on which boot
- [ ] #4 A go/no-go with the numbers, put to Robert by DM
<!-- AC:END -->
