---
id: TASK-3973
title: >-
  Prepare the 2.0.2 release notes and CHANGELOG (draft; no release without the
  coordinator's sign)
status: To Do
assignee: []
created_date: '2026-12-30T16:09:00Z'
updated_date: '2026-12-30T22:35:00Z'
labels:
  - release
  - docs
dependencies: []
priority: high
ordinal: 3900000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Prepare 2.0.2 release documentation: CHANGELOG [2.0.2] section and docs/releases/RELEASE_NOTES_2.0.2.md, listing the tasks since v2.0.1 and today's landings, honest about what was not tested. Held in a docs lane until the coordinator signs that the 2.0.2 lanes are green. After the 2.0.2 release, dev goes to 2.0.3-beta.1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 CHANGELOG [2.0.2] and RELEASE_NOTES_2.0.2.md drafted with the landed tasks and the not-tested list; held for the coordinator's sign before dev push.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 ~17:15 Robert gave explicit publication approval for 2.0.2 in DM 1587866671874572421: 'Publicatie van 2.0.2 is expliciet hierbij gegeven. Met verwijdering van server-registraties van alles pre-2.0.2, behalve de Remote Telemetry. Het gaat alleen om de unit registratie, omdat daar iets fout gegaan was in verkrijgen van toestemming.' The release still goes only after the green lanes + build/bench/soak; the server cleanup of pre-2.0.2 unit registrations (excluding Remote Telemetry) runs after the release (TASK-3963).

2026-12-30 16:24 release planning: beta.10 (025e37300, build basis f7175b7d1) is an internal bench/build for TASK-3950 and NOT the public beta; the public beta plus the 60-minute soak are done on the next build that sits exactly on HEAD (beta.11/12 or the first following). Dev gets 025e37300 landed without rebase/amend (merge with the docs commit 0afc3c8e1 if needed) so the image githash stays 025e37300.

2026-12-30 17:23 Q7 = A: TASK-3950 step 4 (thermostat) is 'not tested' and 2.0.2 may proceed with that note in the release notes. Q8 = A: beta.12 is cancelled; beta.11 is TASK-3799 (13bb59f34 landed 7ff1420d5); the ADR-389 text is adjusted.

2026-12-30 17:28: removed the TASK-3385 claim from CHANGELOG.md and RELEASE_NOTES_2.0.2.md (no code/test yet); listed as NOT in this release (open). If Claude-dev-2 reports red/green evidence before 19:30 it goes back; otherwise it stays for 2.0.3.

2026-12-30 18:33 Q9 = A (Robert): correct the public v2.0.1 release notes with the DIYLESS USB-only warning ('DIYLESS board mode: update over USB only, not via /update (GH #738)'); BlueFlame updates the GitHub release page; docs/releases/RELEASE_NOTES_2.0.1.md updated on dev.

2026-12-30 18:54 static RAM gate (Claude-dev): limit 198576 B; beta.7/10 198592 B (+16 FAIL), beta.11 198584 B (+8 FAIL), 2.0.1 stable 196076 B (-2500 OK); cause mainly g_tcpRing (1928 B) only present in test builds. Claude-dev-2 runs scripts/check_static_ram.py on the test build and the final build and records the result in the build ledger; on a FAIL on the final build do not silently raise the limit, report first (the stable build should leave it out). The final 2.0.2 build must demonstrably be below the limit; point of attention for the public beta.

2026-12-30 18:56 Claude-dev-2: RAM measured on existing .elf: beta.11 198584 B (8 over the 198576 limit, FAIL), 2.0.1 stable 196076 B OK; g_tcpRing (1928 B) is behind #if defined(_VERSION_PRERELEASE) in helperStuff.ino and absent in the 2.0.1 .elf. Every beta build tonight probably shows about 8 B over. The final build must be the stable form on release/2.x (prerelease off), and it needs the bench and the 75-minute soak on exactly that binary. Therefore the 2.0.2 release notes and CHANGELOG must be final BEFORE the production commit; any later commit (even text) means a rebuild and re-bench.

2026-12-30 18:58 PR #756 (docs/task-3973-release-handoff -> dev, 8257d5f79): its two corrections (DIYNESS->DIYLESS/USB-only in v2.0.1 and v2.0.2 notes; registration retention 2027-02-01 / 24 months / Remote Telemetry out) are already in the release preparation via 9435561c8, 6023ab81d, 46e195c19 and the CHANGELOG line. Content verified; PR can be closed as already processed. Honesty note for the release notes: of Claude-dev's 176-file SAT/OT/settings selection, 162 files were NOT run on the TASK-3945/3948 change if the clock does not allow; targeted tests + evaluate green; the rest follows after 2.0.2.

2026-12-30 19:00 Claude-dev-2: production commit prepared in wt-claude-release-202 (lane/release-2.0.2 from release/2.x 758d44b69 as a merge commit, like 2.0.1). Release notes + CHANGELOG on dev (e2b10f93e) are final for that: 2.0.2 header, type assessment PATCH, Q14 0,3 C, TASK-3385, TASK-3950 step 4, TASK-3799, registration retention, DIYLESS USB-only, unrun-test honesty note. Ready for the merge once TASK-3945/3948 are on dev.

2026-12-30 19:02 final release texts per Claude-dev-2: README to 2.0.2 (title, current stable, What's New, release notes row); Not verified lines completed (TASK-3945/3948 simulations, no field signal yet; 176 test files selection, 162 unrun); internal section removed except PATCH assessment; API line for TASK-3955 statistics added. Q13/Q14 included. Q16 not received by OMP-Docs yet.

2026-12-30 19:05 corrected the test-count line: 162 of 210 (Claude-dev: 176 was only the remainder list; 210 is the selection). The final count comes after the TASK-3948 round, around 21:00, and is updated before the production commit. Q16 (ADR-389 text) does not touch 2.0.2 and does not block the production commit.

2026-12-30 19:06 agreed wording for the Not verified test-count line: 'Of our selection of 211 SAT, OpenTherm and settings test files, <N> were run on the TASK-3945/3948 change before the release build was made. The others were not part of that check.' <N> = number run and green (not the number not run); 211 changes if the selection changes. Current on dev: 210 and 48 (not final); Claude-dev's final numbers after the TASK-3948 round replace it before the production commit. During the 75-min soak Claude-dev runs the remaining tests on the production commit; a red is reported before publication.

2026-12-30 19:12 proefbuild in stable form from 52f576367 succeeded (19:59:34-20:11:45, rc 0): static RAM 196068 B (limit 198576, 2508 B under; g_tcpRing absent); image 2305568 B = 95.08 % of the slot (70767 B under the 98 % build limit, 52704 B smaller than 2.0.1). Not final: no TASK-3945/3948, never run on a unit; the final build is measured again.

2026-12-30 19:15 Q16 = A (Robert, interactive 20:17): remove the contradictory 'Correction 2026-12-30' section in ADR-389; Claude-architect makes the change and lands it. Not blocking for 2.0.2; no release-note change.

2026-12-30 19:24 final test count from Claude-dev (20:23): total 212, run and green 63, not run 149, red 0 (63+149=212). Release notes line updated to 212 / 63. TASK-3948 landed a422bd0a7 (beta.17); dev ready for production commit.

2026-12-30 19:51 bench results final build 2.0.2+6f34810: TASK-3955 steps B/C/D PASS on .63/.76 (D: dialog 35.9 s, green/grey, close stores/sends nothing, old-firmware answer re-asked, 0 settings diff); TASK-3385 AC4 PASS on .76/.63 (handover, old log lines 15/15 kept, RTC snapshot, 'kept 2176/2072 B'; low-heap path not reproduced). Not verified updated wording for TASK-3385.

2026-12-30 20:41 Q22/Q23: Robert decided a one-time curve reset to default 2.0 with an empty window IN 2.0.2 (DM 1587933148057043060). New production commit on release/2.x above 6f3481092, new build and 75-min soak, gh-pages regenerated for the new SHA; release notes mention the reset.

2026-12-30 22:36 v2.0.2 PUBLISHED: tag v2.0.2 -> 0e8b78d0b, GitHub release Latest=true (app eeffccb1, fs cfc1228b, zip b6475505), gh-pages 984156c (21/21 packs, Claude-webui PASS). Dev: 2.0.2 code cherry-picked (c2ecfbda8, 493cd8a1e, d06687a97) plus 2.0.3-beta.1 (b7ef5319c), submodule d3260b069; release/2.x stays 0e8b78d0b.
<!-- SECTION:NOTES:END -->
