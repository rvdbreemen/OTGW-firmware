---
id: TASK-3614
title: >-
  Host C++ test harnesses rotted: stub
  serviceDeferredOTlines/heldFrameAwaitsPair, strlcpy guard, loud
  missing-function guard, read reboot_log and dhw failures
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-20T13:17:26Z'
labels:
  - tests
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3608000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
WSL g++ sweep of test/host on 2026-12-20: test_boiler_unsupported_origin, test_local_frame_consumers, test_raw_passthrough do not compile (serviceDeferredOTlines, heldFrameAwaitsPair not declared; OTGW-Core.ino:584, :6600, :6632), the first two also hit strlcpy extern/static in WSL glibc. test_reboot_log_reset_raw is RESULT FAIL, test_dhw_water_meter compile failed, cause unread. The laptop run counts them skipped (no native host compiler), so the rot stayed hidden. Test-only; a real firmware bug stops the work and goes to the coordinator first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The 3 harnesses compile again, each fix one commit, red output on dev before and green after (WSL g++)
- [ ] #2 strlcpy clash guarded and the choice explained
- [ ] #3 A cheap guard makes a harness fail loudly when a cut-out region calls a function it neither cuts nor stubs, red on a mutant
- [ ] #4 test_reboot_log_reset_raw and test_dhw_water_meter failures read, fixed test-only or reported as real bug before touching src
- [ ] #5 test_local_recording_redaction listed as NEEDS-VS with the exact MSVC command for otgw-docs
<!-- AC:END -->
