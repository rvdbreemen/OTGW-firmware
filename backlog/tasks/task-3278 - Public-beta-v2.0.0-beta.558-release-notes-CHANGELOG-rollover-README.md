---
id: TASK-3278
title: Public beta v2.0.0-beta.558 release notes, CHANGELOG rollover, README
status: Done
assignee:
  - '@claude'
created_date: '2026-12-05T05:22:00Z'
updated_date: '2026-12-05T07:02:00Z'
labels:
  - release
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1256000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Phase 1 and 2 of /beta-release-2x for the candidate carrying beta.558 (firmware commit ae139b4ca, origin/dev 3160e6a5f). Notes bundle every change since v2.0.0-beta.537. Docs only, no version bump; the tag carries beta.558.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 RELEASE_NOTES_2.0.0-beta.558.md exists, every TASK id in the code range is in the plain list or the internal line, grep checks clean
- [x] #2 CHANGELOG rolled over to [2.0.0-beta.558] and README links the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 06:3x otgw-docs: notes, CHANGELOG rollover and README written in wt-beta558 on origin/dev 2856dcbb9 (candidate firmware ae139b4ca, origin/dev 3160e6a5f is its ancestor-or-equal for src/). No version bump: version.h says beta.558. Not pushed; waits for the coordinator slot.

ID cross-check: git log v2.0.0-beta.537..origin/dev has 50 TASK ids; 18 are named in the notes as changes, 32 are in the one internal line (docs, tests, bench notes, a Discord watch script, task administration): 1711 1974 2038 2911 2916 2949 3018 3035 3047 3089 3151 3153 3167 3177 3199 3213 3219 3233 3236 3237 (already in beta.537) 3253 3256 3257 3259 3261 3262 3264 3267 3268 3269 3270 3274.

SAT block for the Sergeant D post (entry numbers stay out of the public text): TASK-3255 PWM pause through a full heating-off (entries 593, 594, ADR-323); TASK-3260 follow-up of 3255; TASK-3180 thermal comfort removed (entries 597, 598, 600); TASK-3178 PWM flag kept over a filesystem update (entries 121, 462 agree); TASK-3129 static sat/* echo; TASK-3254 sat/outside_src (no control change).

Not verified by me: no 24 h soak, no macOS run; Credits page, OT log arrival stamps (TASK-3234) and phone layout (TASK-3225) not seen on a unit by me; German and Greek wording not native-reviewed. Known issues taken from the coordinator order 06:19: SAT page 503 low heap on a 20 KB unit (TASK-3179 AC5), TASK-3109 four tabs, de/el wording.

2026-12-05 08:0x otgw-docs: v2.0.0-beta.558 published 2026-12-05 08:00 local (07:00:30Z per coordinator); tag v2.0.0-beta.558 on 23d7cb56b (git ls-remote --tags origin: 23d7cb56b5e0 for the peeled tag); soak: ledger OTGW-field-data/_builds/2.0.0-beta.558+23d7cb5.md line 2026-12-05 07:59, 1 h passive soak PASS 06:58:01-07:59:08 on .63, bootcount 28 constant, no crashlog, MQTT connected; #alpha-testing zip message 1578667679982559272 (coordinator, not read by me). AC1: notes file on origin/dev 23d7cb56b, grep checks and ID cross-check clean (notes above). AC2: CHANGELOG [2.0.0-beta.558] and README link in the same commit.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Public beta v2.0.0-beta.558 docs: RELEASE_NOTES_2.0.0-beta.558.md, CHANGELOG rollover and README in 23d7cb56b, pushed to origin/dev (rev-parse, ls-remote and empty git cherry quoted in the push report), tagged v2.0.0-beta.558 on that commit, published 08:00 local. Checks: grep TODO/TBD/XXX/em dash and relative links empty; python evaluate.py --quick 104 passed 0 failed; 50 TASK ids in v2.0.0-beta.537..origin/dev, 18 named, 32 in the internal line. Soak: 1 h passive on .63, ledger line 07:59. Not verified by me: the GitHub release page content, the Discord posts, a 24 h soak, macOS, Credits page and OT log stamps on a unit, de/el wording by natives.
<!-- SECTION:FINAL_SUMMARY:END -->
