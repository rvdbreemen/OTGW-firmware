---
id: TASK-3852
title: 'Review PR #750: boot id and control revision on GET /api/v2/otgw/overrides'
status: Done
assignee: []
created_date: '2026-12-25T08:54:21Z'
updated_date: '2026-12-28T19:04:08Z'
field_updated_at:
  content: '2026-12-28T19:04:08.940Z'
  status: '2026-12-28T19:04:08.940Z'
labels:
  - github
  - pr
milestone: 2.0.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/pull/750
  - TASK-3627
priority: high
ordinal: 3808000
workflow_history:
  - at: '2026-12-25T08:54:23Z'
    status: To Do
  - at: '2026-12-28T19:04:08Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3, 4, 5, 6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
An external draft pull request, https://github.com/rvdbreemen/OTGW-firmware/pull/750, by MrBambix, opened on 2026-12-24 against dev. It belongs to issue #737 and TASK-3627.

It adds a boot id and a control revision to GET /api/v2/otgw/overrides. It changes five firmware files, one of them new, and seven existing tests, and adds one test file.

Robert welcomed the change on 2026-12-22 for a release after 2.0.0, so the milestone is 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The pull request is reviewed against the four changes of the review by otgw-architect (OTGW-field-data/_comms/gh737_review_architect_2026-12-24.md)
- [x] #2 The changes in the existing tests are reviewed: no test checks less than before without a reason
- [x] #3 The tests and the build are green on the head of the pull request
- [x] #4 Bench-tested by the bench-tester
- [x] #5 Merged only after a yes of Robert for this pull request
- [x] #6 The counter also goes up when the thermostat itself ends a TT= or TC=, on every supported board: the OTGW32 and the Original OTGW; a test is red on the old code and green on the fix for both
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-27, 08:50, to the question when to merge PR #750 (code good, 4 test conflicts, extra RAM while 16 B is left, not built and not on a bench): "Toch in 2.0.0". The option said: it can go with RC5, but needs the conflicts solved, room in RAM, a build and a bench run. This replaces his earlier "not for 2.0.0". Milestone 2.1.0 to 2.0.0. It comes after RC4 (beta.1017). Nothing is ticked: the pull request is merged only when criteria 1 to 4 are met.

Robert, interactive in the coordinator session, 2026-12-27, 08:57, on PR #750 and the memory it needs: "Onderzoek wat P750 zo enorm veel geheugen kost voordat je überhaupt de volgende stap met Mersie doet leg mij dat uit en geef mij alternatieve hoe dit kunnen oplossen". So nothing is merged now: first the explanation of the memory cost and the alternatives go to Robert. The milestone stays 2.0.0 until he decides otherwise.

Robert, typed in the coordinator session, 2026-12-27, 09:06: "Om PR750 te mergen, moet de geheugen vrijgemaakt worden. Laat heap op zoek gaan naar geheugenruimte en laat hem op zijn minst 3 voorstellen doen hoe we dit kunnen oplossen. Wees agressief in je pogingen. En doe je best." The room comes from TASK-3755, TASK-3905 and TASK-3906, all for RC5. The pull request needs 24 to 40 B according to its review; 16 B is free now. Nothing is merged yet, and #5 still asks for his yes on this pull request.

Robert, interactive in the session of otgw-dev-2, 2026-12-27, 09:46, on PR #750: "Overnemen zoals hij is (Recommended)". The text of that choice: "Kost 8 bytes en past. Ik maak de merge klaar voor RC5: vijf testbestanden aanpassen, volledige testronde, build en bench. Is dat groen, dan geldt dit als je ja om PR #750 te mergen." So #5 is met only when the full test run, the build and the bench are green.

From otgw-dev-2, 2026-12-27: merge prepared for RC5 as beta.1026, local merge commit f360a3d5e with the commits of the author in it, not on dev yet. Static RAM +8 B and image +512 B, measured on the source of beta.1017. Together with TASK-3738 and TASK-3908: 204352 B, 8 B less than the baseline. The bench steps are written. ADR-427 (Proposed) describes the two new fields and waits for Robert.

2026-12-27, 10:00: the merge for RC5 is now d445231a0. The firmware equals f360a3d5e; only the API README, the C4 text and the CHANGELOG changed. They now say that the counter does not go up when the thermostat itself ends a TT= or TC=, for example because somebody turns it. So GH #737 is solved only in part. ADR-427 says the same and was read against the code by otgw-docs.

Robert, interactive in the coordinator session, 2026-12-27, 10:06, on ADR-427: "Eerst OTGW32 meetellen". The question: the counter does not go up when somebody turns the thermostat and so ends a TT= or TC=, so GH #737 is solved only in part; accept the ADR and keep the PR in RC5? The option that he chose: "Lijkt 1 regel voor de OTGW32, extra commit in RC5; de Original OTGW blijft beperkt. ADR-tekst wordt dan aangepast." So the PR stays in RC5 with an extra commit of otgw-dev-2 (beta.1028), and ADR-427 is not accepted yet. This replaces the last sentences of the note of 10:00 for the OTGW32.

Robert, typed in the coordinator session, 2026-12-27, 10:21: "Verder moet je de veranderingen waar je de tellers ophoogt voor alle boards ondersteunen, niet alleen voor OTG 32. Dus ook de original OTGW moet het krijgen." This replaces "de Original OTGW blijft beperkt" in the note on 10:06. #6 is new and holds this choice.

RC5 close-out 2026-12-28 (otgw-docs), evidence read back: #1 _comms/pr750_review.md (otgw-architect, 2026-12-25): the four changes of the design review are checked and the second read shows A, B and C solved; #2 the same review records the conflicts and compile findings and their repair, the full round is green; #3 tests/test_control_revision.py 6 of 6 OK in the full round (_evidence/rc5b-full/result.txt 16:48:55) and build beta.1044+4526820 SUCCESS (ledger 07:04); merged in RC5 (6e4ad70d2, beta.1026); #4 bench beta.1044: .63 s6 PR 750 PASS (bench-63/1044/s6.out 4.1 to 12) and unit 2 run_part2c.out 4.1 to 4.16 PASS (ledger rows 15:09 and 15:12); #5 Robert, interactive 2026-12-27 09:46: "Overnemen zoals hij is (Recommended)", and 08:50 "Toch in 2.0.0"; merge 92666027f and 6e4ad70d2; #6 be03fb175 (beta.1028) counts when the thermostat ends a TT= or TC= on both boards, tests/test_control_revision.py includes the PIC thermostat-end case and the OT-Direct case and passes 6 of 6.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #750 (GitHub #737) by MrBambix merged in RC5: GET /api/v2/otgw/overrides returns boot_id and control_revision; the counter goes up on an accepted TT=, TC= or GW= command, on a mode change, on a PIC restart and when the thermostat itself ends a TT= or TC=, on both boards (commits 92666027f, 6e4ad70d2, be03fb175; in v2.0.0-beta.1044). Review _comms/pr750_review.md; tests/test_control_revision.py 6 of 6 and build beta.1044 green; bench beta.1044 .63 s6 and unit 2 4.1 to 4.16 PASS; Robert approved the takeover on 2026-12-27; CHANGELOG, API README and ADR updated.
<!-- SECTION:FINAL_SUMMARY:END -->
