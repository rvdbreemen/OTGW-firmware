---
id: TASK-4079
title: 'Release texts for the stable 2.1.0: notes, CHANGELOG and README'
status: In Progress
assignee:
  - '@claude-docs'
created_date: '2027-01-02T19:07:53Z'
updated_date: '2027-01-02T21:54:31Z'
field_updated_at:
  status: '2027-01-02T21:47:17.906Z'
  content: '2027-01-02T21:54:31.792Z'
labels:
  - docs
milestone: 2.1.0
dependencies: []
references:
  - backlog/tasks/task-4025
priority: medium
ordinal: 3924000
workflow_history:
  - at: '2027-01-02T19:07:55Z'
    status: To Do
  - at: '2027-01-02T21:47:17Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The texts of the 2.1.0 betas were made under TASK-4025, which is Done. The stable release needs its own task. Ordered by OMP-Coordinator, 2027-01-02 19:58. RELEASE_NOTES_2.1.0.md is a draft; its lists Tested and Not tested are not final. Publishing is not part of this task: a stable release needs a separate yes from Robert.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 RELEASE_NOTES_2.1.0.md names every user-visible change since 2.0.5, checked against the commits up to the release commit; what is left out is named in the notes of this task with the reason
- [ ] #2 The lists Tested and Not tested come from the ledger of the build that is released; nothing tested only on an earlier build is presented as tested on this one
- [ ] #3 The CHANGELOG has a 2.1.0 section and an empty Unreleased section, and the README names 2.1.0 as the stable 2.x release
- [ ] #4 evaluate.py --quick shows no new failure, and the notes hold no open places, no relative links and no long dashes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert on the stable 2.1.0 and the field test of GitHub #757, Discord DM, 2027-01-02. 21:49, 1589022972511784961: "Indien hij niet reageert binnen 24u naar de eerste beta post van 2.1.0 dan publiceren we de release." 22:33, 1589033877891059754 (BlueFlame reports it as a reply to 1589029553597186090, which says that the reporter was asked to test with beta.12): "Als hij niet binnen 24u reageert, gaan we publiceren, en dan horen we wel wat hij ervan vind." Neither message says from which moment the 24 hours count; BlueFlame asked that in 1589023575422279882 and there is no direct answer to it. For the release notes: under Not tested they say that nobody has yet seen on a real installation that the boiler follows the thermostat after SAT stops because the confirmation is missing (TASK-3986, criterion 21), unless a field report comes in first.

The start of the 24 hours is settled. Robert, Discord DM, 2027-01-02: 22:35:56, 1589034535662657638: "beta.12 van vandaag."; 22:36:29, 1589034675513594011: "Om heel eerlijk te zijn, vanaf de laatste update van het issue van Dafik." That update is comment 8314518909 on GitHub #757, 2027-01-02 19:09:51 UTC, so the 24 hours end on 2027-01-03 at 19:09:51 UTC, 20:09:51 local time. This replaces the sentence above that the start is not known. OMP-Coordinator gave the go for the texts at 22:38. OMP-Coordinator has the separate question for the publication itself put to Robert after that moment.

Draft of RELEASE_NOTES_2.1.0.md brought up to 2.1.0-beta.12 on 2027-01-02, compared with the commits and the content of src/ since v2.0.5. Added: frost protection that ends in a heating pause (TASK-3979), the word "measured" with the temperature difference (TASK-4009), the matrix of OT Support (TASK-3624), and a block that nobody has seen the stop on a real installation. Taken out: the older admin route (TASK-4055), because v2.0.5 already has it. Left out because a user does not notice it: the bench tool for late OpenTherm frames (TASK-3920), which is not in the normal image. Tested and Not tested are provisional until the ledger of the released build is there. The CHANGELOG section and the README wait for the release commit: until then they would say that 2.1.0 is the stable release.

Robert, Discord DM 1589037511638782013, 2027-01-02 22:47:45, the answer to the question which code becomes 2.1.0 (1589037264015728651; our advice was 2.1.0-beta.12 as it is): "neem datakn 4074 en 4029 mee, en bouw een volgende versie. Push die beta eruit. En informeer Dafik." So the next public beta has TASK-4074 and TASK-4029, and the notes of 2.1.0 follow the code of that beta. The numbers beta.13, beta.14 and beta.15 are already used by builds, so the number of that beta is the one of the build that is published.
<!-- SECTION:NOTES:END -->
