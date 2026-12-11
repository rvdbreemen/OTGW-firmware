---
id: TASK-3384
title: >-
  /update: the wait after the settle countdown shows what it waits for and the
  boot-timeout advice is Try again, not reload
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-10T20:21:23Z'
updated_date: '2026-12-11T06:35:06Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1318000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field report: tester will_85903, 10 Dec 2026 (#beta-testing, follow-up 21:14 local): the in-app update ran twice for the same tester and both times the page stayed on "The new firmware is running. Letting it settle: 1 s", then showed a message; he reloaded the page and the unit came back with firmware beta.584 and an older filesystem (banners with filesystem a16d813 and 46af8c8). Related to TASK-3383 (repair offer after the fact); this task is the prevention side.

Verified in update.html on origin/dev 0acf7eda4: (D1) doSettle() counts 35 s down and then calls waitMain(60000) without a new status text, so the last line ("... 1 s") stays for the whole wait of up to about 69 s, and the cause of a failing poll is never shown although causeOf() exists. (D2) when that wait times out, the message says "within two minutes" for a 60 s wait and its advice is "Wait a minute and reload this page"; the orchestrator state is only in memory, so a reload loses the web-files step for good, while the page's own Try again button resumes correctly from the stopped step with the files still in memory. waitMain also has no 401/403 handling (waitSafeboot has).

Why the wait failed on the tester's unit is NOT determined: the unit answered a fresh page load right after, but the poll in the old page got no 200 with the matching fwversion for 60 s. This task makes the page show the cause and stop giving advice that destroys the recovery; it does not claim to fix the cause.

Scope: web page only (src/OTGW-firmware/webui/update.html and its test). No change to what the device or the safeboot updater does. No SAT, no ADR.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After the settle countdown the step text changes to "Waiting for the unit to answer..." and names the last cause of a failing poll (busy, timeout, net or auth, from causeOf), updated on every poll, instead of staying on "Letting it settle: 1 s"
- [ ] #2 The boot-timeout message and its recommendation name the real wait (60 s after the settle, 120 s for the boot wait) and say to press Try again and not to reload, because a reload loses the web files step; Try again resumes from the stopped step with the files already in memory
- [ ] #3 waitMain treats HTTP 401 and 403 like waitSafeboot does: a message about the admin password at once, not a silent 60 s wait
- [ ] #4 The orchestrator test fails on the old code (text stays at "1 s", the advice says reload, a 401 waits 60 s without a message) and passes on the fix; the existing update-orchestrator, update-github-source and update-manual-unchanged tests stay green; webui tests run one file per node --test call
- [ ] #5 Real-path check by the bench-tester on a unit through /update (file chooser) and through the in-app button: the happy path is unchanged and ends with a hash-check match and fs_hash equal to the new githash; evidence in the build ledger
- [ ] #6 No change to what the device or the safeboot updater does: the change is the web page update.html and its test only, stated in the final summary
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Priority is high (maintainer coordinator, 10 Dec 21:19): the in-app update is the default path of the public betas, so a flow that strands users on a firmware/filesystem mismatch produces real victims.

Facts (read-only on origin/dev 0acf7eda4): tSettle = 35000 (update.html:419); doSettle() :497-505; waitMain :437-451 (GET /api/v2/device/info with a 4 s timeout, fallback GET /info, every 1.5 s, success only on 200 + JSON + fwversion equal to c.E); boottimeout message and recBoot :422 and :461-463; Try again is shown for every stop except rollback, wrongver and nosb (:955-957) and resumes with go(stage). The settle step is silent by design (update-orchestrator.test.mjs:436 asserts no traffic while the unit settles); only the text after the countdown is missing.

Open: why the 60 s poll failed on the tester's unit. Candidates (inference): a second restart or a busy answer (503/429) of the new firmware, a 401, the network. The bench-tester polls GET /api/v2/device/info once per second from the app boot to +100 s on the next OTA cycle (coordinator relays) and records status and latency per second.

Process: this task file lands through one docs-only commit with TASK-3383; code starts only after the task file is on origin/dev and the coordinator says go. The plan (files, approach, how the red test fails on the old code) is quoted to the coordinator before any code, because update.html is the update path.

Waiver AC5b (Robert, DM 1580814347352154134): "A"

Waiver detail for AC5b, recorded by otgw-docs on the coordinator's order (2026-12-11). Robert's answer 'A' is the text exactly, a reply in his DM channel to the coordinator's DM 1580734532427190394, which named the action: AC5b dropped for the push only, never AC5a, plus a follow-up task for a post-publish check. Text of the waived AC 5b: the same check through the in-app GitHub button, provable only on the first release pair N to N+1 where N contains this change. (On origin/dev the task file still carries one line, AC5, 'Real-path check by the bench-tester on a unit through /update (file chooser) and through the in-app button ...'; the split into 5a and 5b is the one in the plan of otgw-webui, whose note is in his lane and not yet on origin/dev.) Risk that stays: a fault in the GitHub download plus wait combination appears only at the first release pair; it fails visibly with Try again, not silently; AC5a exercises the same waitMain/doSettle code on hardware; stub proofs 18/18 and 10/10 and the page test. Follow-up task: TASK-3399 (post-publish check on the first release pair N to N+1 carrying TASK-3384), created by otgw-webui in his lane (commit 5ac5a97d6, not yet on origin/dev at the time of this note). AC5a is NOT waived and stays open for the bench-tester. No AC ticked by this note.
<!-- SECTION:NOTES:END -->
