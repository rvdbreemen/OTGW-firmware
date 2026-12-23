---
id: TASK-3737
title: SAT loop test harness never sets the CH enable bit of MsgID 0
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T10:51:11Z'
updated_date: '2026-12-23T15:54:41Z'
field_updated_at:
  status: '2026-12-23T15:54:41.056Z'
  assignee: '2026-12-23T15:54:38.235Z'
  content: '2026-12-23T15:54:41.056Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 3704000
workflow_history:
  - at: '2026-12-23T15:54:38Z'
    from: To Do
    status: In Progress
  - at: '2026-12-23T15:54:41Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tests/sat_loop_driver.inc:55 sets Statusflags to 0x08 or 0, never the master CH-enable bit 0x0100. SATcycles.ino:1016-1018 counts a CH sample from that bit, and SATcycles.ino:925 returns SAT_CYCLE_UNCERTAIN for an unknown kind, so a cycle verdict on this harness is "uncertain". Tests only, no firmware change. otgw-dev-2 has the list of affected test files.
Start after RC1. Robert, interactive 2026-12-23 11:42: "Fout in SAT-testopzet (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The test files whose result rests on the missing bit are listed
- [x] #2 The harness sets the CH-enable bit when CH is active, and every listed test is run again; a changed result is named and explained
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23 otgw-docs, list from otgw-dev-2 (sources of 6b7404298, beta.767; OTGW-field-data/_comms/sat_harness_ch_bit_2026-12-22.md, last section): 21 test files run on tests/sat_loop_driver.inc without the CH-enable bit. Line tried: OTcurrentSystemState.Statusflags = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x0100 : 0);

Green with that line, set by hand on 2026-12-22 on older commits, to be repeated (10, all test_sat_*): flow_resume_3036, pwm_handback_3312, frost_flow_handback_3336, fault_after_handback_3386, fault_characterisation_3386, fault_frost_3424, fault_pause_3386, flow_fault_quiet_handback_3036, loop_branches, loop_integration. Not run with it (11): min_start_setpoint_3269, mm_pwm_zero_3143, outside_fault_handback_3402, outside_src_3254, pwm_first_start, pwm_flag_writes_3392, pwm_pause_3255, pwm_pause_3260, static_echo_3129, thermal_learning_gate, valves_open_cycling_3507. test_sat_verdict_heating_off_3311 uses the same driver and sets the bit itself. A file that goes red with the bit set is a result to look at first, not a reason to change its expected values.

2026-12-23, SAT session. The driver tests/sat_loop_driver.inc now sets the master CH-enable bit (0x0100) while CH is active. The 21 files of both lists above and test_sat_verdict_heating_off_3311 ran again with it, 22 files: all green, no expected value changed. Host runs; the driver is test code, so there is no firmware build.

One test did not guard what it claimed: the no-marker mutant in test_sat_verdict_heating_off_3311 looked only at the marker, so it stayed green with the old driver too. It now also asserts the switch to PWM between 600 s and 760 s. Proof: that test alone is green with the new driver and red with the old one (AssertionError: '2' not found in []: cold_cutoff: the false seconds did not lead to a switch to PWM).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The loop test driver sets the CH-enable bit of MsgID 0 when CH is active. AC1: the affected files are listed in the notes. AC2: 22 files ran again, all green, no expected value changed; one mutant test did not guard what it claimed and is repaired, green with the new driver and red with the old one. No firmware change, so no build and no bench test.
<!-- SECTION:FINAL_SUMMARY:END -->
