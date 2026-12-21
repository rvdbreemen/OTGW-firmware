---
id: TASK-3637
title: Public beta 2.0.0-beta.694
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T11:43:02Z'
updated_date: '2026-12-21T11:46:37Z'
labels:
  - release
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3629000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tracking record of the public beta v2.0.0-beta.694 (tag on b8f4f1c46, published 2026-12-21 12:39 with scripts/beta_publish.py, release https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.694). Build ledger: OTGW-field-data/_builds/2.0.0-beta.694+b8f4f1c.md.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Publish read-back (otgw-docs, 2026-12-21 after 12:39): tag v2.0.0-beta.694 annotated, ^{} = b8f4f1c46; release isDraft false, isPrerelease true; releases/latest still v1.7.11; beta_publish.py --yes-publish rc 0, '[ 9] re-downloaded 11 assets, every sha256 equals the local file'; Pages gh-pages 615962ad6..7017ae8f2, check RESULT: PASS on the draft and on the published release; channels.json beta = v2.0.0-beta.694 (read live). Flash zip sha256 786e16d717a05d163f85cee0af59733e672c3d58cae21995d2272c949538d6ec, ino.bin f003815e70c785fdaa72b5c42e2c1f9d7dda370402bbf7cb1fadceb321d9f8b0.

Soak waiver: 15 min on .63 instead of 60, Robert interactive 11:44 in the coordinator session, verbatim: "We zijn weer thuis, publeiek beta's mogen, soak mag ingekort worden tot 15 minuten om een beta te publiceren voor deze keer." Soak PASS (bench-tester, 7 polls 12:10 to 12:28, boot 21 steady, crashlog none, MQTT true, PIC ON, wifi_outages 0). Published with the new beta_publish.py --soak-waiver (TASK-3636); the waiver is in the ledger (bench-tester and coordinator waiver rows 12:36) and in the PUBLISHED line. Risk that stays: 15 min shows no slow heap trend or leak.

Not run: scripts/host_cpp_sweep.py (beta skill Phase 2 step 4); no heavy slot, CPU 99.9 percent per the coordinator. Not tested in this beta: anything on a real boiler, the capture scripts on Windows, Linux or macOS, a soak over 15 min before the publish, a real customer unit; several items are host-tested only (listed in the release notes).

Alpha track: discord-post-build.sh refused the 694 zip post in its dry run ('prerelease 2.0.0-beta.694 is not newer than the newest published 2.0.0-beta.695'; 695 posted 11:40Z, message 1584536141502095474). Not worked around. The coordinator posted the #alpha-testing note instead (message 1584536720987394050). #beta-testing announcement by BlueFlame, 5 parts, ids 1584536167305580564 to 1584536225296163008.

Findings during the release: (1) src/OTGW-firmware/settingsHelpGz.h was stale since 67f86848f (TASK-3581); the build regenerated it (help JSON 19893 to 20050 bytes), so the binary carries the right text; fixed in 2842f19f8 by otgw-dev-2; gate follow-up TASK-3638. (2) The OpenTherm submodule checkout was at 51aa68e while HEAD recorded e150abf (TASK-3620) in wt-docs-gate, and per the coordinator in a second worktree; fixed by hand with git submodule update before the build; pre-check follow-up TASK-3639. (3) The beta.694 notes were composed from beta.642 (the last public tag); the order named beta.671, which was never a tag.
<!-- SECTION:NOTES:END -->
