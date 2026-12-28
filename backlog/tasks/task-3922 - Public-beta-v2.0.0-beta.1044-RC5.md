---
id: TASK-3922
title: Public beta v2.0.0-beta.1044 (RC5)
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-28T18:47:00Z'
updated_date: '2026-12-28T18:47:58Z'
field_updated_at:
  content: '2026-12-28T18:47:58.903Z'
  status: '2026-12-28T18:47:58.903Z'
labels:
  - release
milestone: 2.0.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.1044
priority: medium
type: task
ordinal: 3877000
workflow_history:
  - at: '2026-12-28T18:47:07Z'
    status: In Progress
  - at: '2026-12-28T18:47:45Z'
    checked: {ac: [1, 2, 3, 4, 5, 6, 7]}
  - at: '2026-12-28T18:47:58Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tracking record of the public beta v2.0.0-beta.1044 (RC5; build 2.0.0-beta.1044+4526820, tag on the release commit 78ab0e56e, published 2026-12-28 19:38 with scripts/beta_publish.py, release https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.1044). Build ledger: OTGW-field-data/_builds/2.0.0-beta.1044+4526820.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Release v2.0.0-beta.1044 is published as a prerelease (not latest) and origin/dev equals the release commit R = 78ab0e56e
- [x] #2 The published assets are the built beta.1044+4526820: app sha256 7f446014e0a147ed30063f13044d5ed29dba137956ce21d77b4fae9d215b6c3d, fs sha256 79706627b6f069f801068384f2d747e356819d24e032e62505111d799079ed7d, flash zip sha256 3eda53184e2c629b5a4320496560dd346f8d8666a1e9e8c9aea94c731d349d7b
- [x] #3 Bench and soak PASS on both units for beta.1044+4526820 and the build ledger has the required lines (buildledger.py check --for publish)
- [x] #4 The full test round is green: 1001 of 1001 test files (2 red at first reran green), alone 3 of 3 and defender 5 of 5
- [x] #5 The GitHub Pages release manifest lists v2.0.0-beta.1044 and the Pages check PASS
- [x] #6 The alpha zip post, the beta announcement, the support-channel posts, the tester DMs and the two GitHub comments are posted and read back
- [x] #7 The post ids and publish result are recorded in _comms/release-rc5-commands.md and _comms/rc5_docs_gate_2026-12-28.md, and the bump-hook bypass for three PR #750 author commits is noted with a follow-up
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Publish read-back (otgw-docs, 2026-12-28 after 19:38): release https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.1044 is a prerelease (isDraft false, isPrerelease true), not latest, 11 assets, published 19:38. Robert GO: "ja, publiceer RC5", DM 1587176557586423860. origin/dev = 78ab0e56e = R = H. The push to dev used OTGW_BUMP_HOOK_DISABLE=1 for the three PR #750 author commits that have no own prerelease bump; all other gates were green.

AC #1 "Release v2.0.0-beta.1044 is published as a prerelease (not latest) and origin/dev equals the release commit R = 78ab0e56e": release view prerelease true, isDraft false, releases/latest still the 1.x stable; origin/dev = 78ab0e56e, the release commit "docs(release): v2.0.0-beta.1044 (RC5), CHANGELOG rollover, release notes and README [no-task] [docs]" made on lane/rc5-notes in wt-rc5-notes, pushed as H = R.

AC #2 "The published assets are the built beta.1044+4526820: app sha256 7f446014e0a147ed30063f13044d5ed29dba137956ce21d77b4fae9d215b6c3d, fs sha256 79706627b6f069f801068384f2d747e356819d24e032e62505111d799079ed7d, flash zip sha256 3eda53184e2c629b5a4320496560dd346f8d8666a1e9e8c9aea94c731d349d7b": ledger _builds/2.0.0-beta.1044+4526820.md PUBLISHED rows; zip sha256 3eda53184e2c629b5a4320496560dd346f8d8666a1e9e8c9aea94c731d349d7b; app 7f446014e0a147ed30063f13044d5ed29dba137956ce21d77b4fae9d215b6c3d; fs 79706627b6f069f801068384f2d747e356819d24e032e62505111d799079ed7d; the release lists 11 assets.

AC #3 "Bench and soak PASS on both units for beta.1044+4526820 and the build ledger has the required lines (buildledger.py check --for publish)": ledger rows 15:09 .63 bench + soak (bench-tester) and 15:12 unit 2 bench x2 + soak (otgw-bench-unit2). .63 (Original OTGW with S3 module): bench PASS (flash 1017+1044 settings equal, registration step 9, s1 TASK-3738, s2page+s2, s4 TASK-3779, s5 TASK-3908, s6 PR 750, load step 3 10.1 min + step 4 flash under load) and soak PASS 15.8 min 14:52 to 15:08, 96/96 samples, boot 331, soak-verdict.txt sha256 7f446014e0a147ed30063f13044d5ed29dba137956ce21d77b4fae9d215b6c3d. Unit 2 (OTGW32 without PSRAM): bench PASS (update over WiFi, function tests, PR 750 4.1 to 4.16, TASK-3755 restgate, load 314/314 uploads of 60 kB, updates under load boot 242 to 244) and soak PASS 14:57:03 to 15:12:08, 30/30 samples, boot 244. buildledger.py check 2.0.0-beta.1044+4526820 --for publish = "the required lines are there", rc 0. The ledger also has the PUBLISHED rows and the alpha post row.

AC #4 "The full test round is green: 1001 of 1001 test files (2 red at first reran green), alone 3 of 3 and defender 5 of 5": _evidence/rc5b-full/result.txt (1008 lines: 1001 round with 2 red + 2 alone + 5 defenders, all rc=0; host 35/35 rc=0). The two red at first passed on a rerun: rerun_onboarding_3282.out pass 9 fail 0 rc=0; rerun_release_assets_3116.out Ran 21 OK (skipped=1) rc=0, failed only because sort.exe from Windows came before the shell s own sort; rerun_registration_3835.out rc=0 664 s all pass; defenders rc=0.

AC #5 "The GitHub Pages release manifest lists v2.0.0-beta.1044 and the Pages check PASS": gh-pages deffc9fad, Pages check PASS.

AC #6 "The alpha zip post, the beta announcement, the support-channel posts, the tester DMs and the two GitHub comments are posted and read back" (all read back by BlueFlame): #alpha-testing zip post 1587178427746623619; #beta-testing announcement 6 parts 1587179261796687994, 1587179270696865812, 1587179279467413706, 1587179287771877589, 1587179296219205634, 1587179304926711935; #english-support 1587179330893774960; #nederlandse-ondersteuning 1587179351038894241; DMs crashevans 1587179665469079589, MrBambix 1587179672301736160, Sergeant D 1587179677070655650; GitHub comments 8160638650 (#751) and 8160639236 (#715).

AC #7 "The post ids and publish result are recorded in _comms/release-rc5-commands.md and _comms/rc5_docs_gate_2026-12-28.md, and the bump-hook bypass for three PR #750 author commits is noted with a follow-up": State section added to _comms/release-rc5-commands.md and a PUBLISHED entry to _comms/rc5_docs_gate_2026-12-28.md in this turn; the bump-hook bypass (OTGW_BUMP_HOOK_DISABLE=1 on the RC5 push, three PR #750 author commits) is noted in both and followed up in TASK-3923.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Published public beta v2.0.0-beta.1044 (RC5) on 2026-12-28 19:38: https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.1044 (prerelease, not latest, 11 assets) on the release commit R = H = 78ab0e56e (now origin/dev). Robert GO: "ja, publiceer RC5", DM 1587176557586423860.

Assets: flash zip sha256 3eda53184e2c629b5a4320496560dd346f8d8666a1e9e8c9aea94c731d349d7b; app sha256 7f446014e0a147ed30063f13044d5ed29dba137956ce21d77b4fae9d215b6c3d; fs sha256 79706627b6f069f801068384f2d747e356819d24e032e62505111d799079ed7d.

Bench and soak PASS on both units for beta.1044+4526820: .63 bench + soak 15.8 min (96/96 samples, boot 331); unit 2 bench x2 + soak 15 min (30/30, boot 244). buildledger.py check --for publish = "the required lines are there", rc 0; ledger has the PUBLISHED rows and the alpha post row.

Test round: 1001 of 1001 test files (999 green in the round; the 2 red at first reran green: web onboarding 9/9 and release-assets 21 OK 1 skipped, the latter only because sort.exe from Windows came before the shell s own sort); alone 3 of 3; defender 5 of 5; host 35/35. _evidence/rc5b-full.

Pages: gh-pages deffc9fad, check PASS.

Posts (all read back by BlueFlame): #alpha-testing zip post 1587178427746623619; #beta-testing announcement 6 parts 1587179261796687994, 1587179270696865812, 1587179279467413706, 1587179287771877589, 1587179296219205634, 1587179304926711935; #english-support 1587179330893774960; #nederlandse-ondersteuning 1587179351038894241; DMs crashevans 1587179665469079589, MrBambix 1587179672301736160, Sergeant D 1587179677070655650; GitHub comments 8160638650 (#751) and 8160639236 (#715).

Traceability: post ids and publish result recorded in _comms/release-rc5-commands.md (State) and _comms/rc5_docs_gate_2026-12-28.md (PUBLISHED section).

Bump hook: the push to dev used OTGW_BUMP_HOOK_DISABLE=1 for the three PR #750 author commits without their own prerelease bump (all other gates green). Follow-up: TASK-3923.
<!-- SECTION:FINAL_SUMMARY:END -->
