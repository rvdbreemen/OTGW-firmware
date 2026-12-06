---
id: TASK-3182
title: 'Waived ACs of 2 Dec 2026: what would prove them'
status: To Do
assignee:
  - '@otgw-docs'
created_date: '2026-12-02T06:03:00Z'
updated_date: '2026-12-06T22:34:59Z'
labels:
  - tracking
milestone: 2.1.0
dependencies: []
ordinal: 1213000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, CLI, 2026-12-02 06:57 (relayed by the coordinator): one tracking task for the ACs that were closed on a waiver on 2 December 2026, with what would prove each. No task per waiver; each original task keeps its waiver text. Waiver wording as relayed by the coordinator.

1. TASK-3016 AC2 (MQTT set command and retained state for the weather location). Waiver: "AC2 device proof not given; host test 8/8 red on old code, green on fix (91ee5fda8, 13ba3977d); TASK-3129 may show it later". Closes with: a bench-tester run on a unit where SAT is active: send sat/weather_lat and sat/weather_lon over MQTT, read the retained values back from the broker, restart and read them again; or the outcome of TASK-3129 (the state is not published while SAT is held back).
2. TASK-3032 AC1 (a thermostat change to a preset value selects that preset). Waiver: "thermostat path not run on a unit (no simulator); 48 tests, 15 new red old/green fix (e23c8f35c)". Closes with: a tester with a real thermostat and Home Assistant doing the three plain steps of OTGW-field-data/_comms/task3032_bench_request.md, or a capture that shows the thermostat-follow adoption and the preset in sat/preset and the climate entity.
3. TASK-3112 AC3 (band pause cooling not flagged as a heating failure, on a unit), plus the missing answer of Sergeant D to Q-428a (the register holds only Robert's choice A, entry 501). Waiver: "not verified on a unit". Closes with: the next capture that has a band pause at maximum duty, showing no false heating-failure event; and Sergeant D's answer to Q-428a recorded as a register entry.
4. TASK-3102 AC6 (bench run of the zone topics). Waiver: the bench was not run. Closes with: a bench-tester run that pushes zone 1 data, reads sat/zone/1/active, output and error and sat/zone_count back, and with no zone data checks that none of them appear.
5. TASK-3123 AC5 (bench n = 3 on the unit without PSRAM). Replaced by the lane A matrix (OTGW-field-data/_train/laneA_matrix_2026-11-27.md: n = 5 per arm, median dead time 159.2 s base against 120.1 s cooldown). The four specific checks are NOT individually proven: (a) no accepted /ws handshake within 30 s after each recovery, (b) no second recovery within 120 s of the first, (c) tabs back within 40 s, (d) the prober load recorded so the result is not credited to the prober; the control run on the build before is the base arm of the matrix. Closes with: a bench run of B1 run 2 with n = 3 that logs these four, on a build with the release defaults (cooldown on, abort off).
6. TASK-1710 AC3 (a fork PR shows the review check as skipped, not failed), plus: the guard is missing on origin/main and origin/otgw-1.x.x (line 16 of .github/workflows/claude-code-review.yml is still the commented "# if: |"; read 2026-12-02). Waiver: PR #702 is action_required and never ran. Closes with: a maintainer approving the workflow run of a fork PR into dev (or a new fork PR) that shows the job skipped; and Robert's decision whether to port the guard to otgw-1.x.x and main.
7. TASK-2922 AC4 (a connected stream that delivers nothing is written as a gap and reconnected), plus the unexplained silence of 13:53:36 to 14:19:01. Waiver: the sleep watcher ships; half-open sessions stay a known gap. AC5 was dropped (the cause of the silence was not found). Closes with: a decision to build the stream watchdog (a host test with a fake socket) and a capture from a Mac that sleeps, showing whether time.monotonic stops (the claim rests on the CPython implementation and indigo's timing).
8. TASK-3106 AC2 (compare with the beta.451 capture of indigo_light), plus ADR-308 still Proposed (read 2026-12-02). Waiver: overtaken by the redesign a45fb2112, entry 513 B and ADR-308. Closes with: a run of the very-low-power counting on a unit (host tests and open-loop replays only so far; the replays never fill a window of 12 counted hours) and Robert's accept of ADR-308 through adr-kit.
9. TASK-3116 AC1, AC4, AC6 (task still open for AC5, see its notes). Waivers: AC1 only v1.7.10 checked, not the oldest 1.x tag with auto-download; AC4 flash_esp.py run from merged-full not done (the beta.458 update page accepted the new flash.zip); AC6 optional, needs a 1.x unit on USB. Closes with: a check of the oldest 1.x tag with auto-download; a bench-tester run of flash_esp.py from merged-full on the first beta built this way; a 1.x unit on USB with the old tool against the fake release (bootcount and settings unchanged).

Related finding, not a waiver: python -m pytest tests/test_beta_publish.py -q gives 8 failed on origin/dev since the build ledger gate of TASK-3176 (it refuses a fake version before the refusal the test expects; the one test re-run passes with OTGW_BUILD_LEDGER=0).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Each waiver listed in the description is either proven by the evidence named there, or dropped by Robert, with the result written in the original task
- [ ] #2 Open points that came with the waivers are settled: the answer to Q-428a, the review guard on main and otgw-1.x.x, ADR-308 acceptance, the unexplained capture silence of 13:53:36 to 14:19:01
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 23:4x otgw-docs, triage check of the nine waivers against origin/dev 5ebc5caa2. Settled since the description was written: ADR-308 is Accepted (2026-12-04, Robert, interactive, relayed 11:52: 'Ja, beide accepteren (Recommended)', ADR-308 front matter); the description still says Proposed, so the ADR-308 part of AC2 and the adr-kit accept part of waiver 8 are done. The rest of waiver 8 (a unit run of the very-low-power counting) stays open. Still open, checked: Q-428a has only Robert's choice A (register entry 501); Sergeant D has not answered, so AC2 point 1 stays open and needs BlueFlame. Owners, per waiver, by what closes it: 1, 2, 4, 5 and 9 need the bench-tester or a tester (units); 3 needs the next capture with a band pause plus Sergeant D (BlueFlame); 6 needs a maintainer approval of a fork PR run and Robert's decision on porting the guard; 7 needs Robert's decision on the stream watchdog plus a Mac capture; 8 needs a unit run. Nothing here can be closed from docs. Not re-run by me: the related finding (8 failed in tests/test_beta_publish.py, OTGW_BUILD_LEDGER=0 passes).
<!-- SECTION:NOTES:END -->
