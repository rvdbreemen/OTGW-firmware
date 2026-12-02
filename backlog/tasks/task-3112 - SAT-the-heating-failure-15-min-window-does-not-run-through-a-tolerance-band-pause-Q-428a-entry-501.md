---
id: TASK-3112
title: >-
  SAT: the heating-failure 15 min window does not run through a tolerance-band
  pause (Q-428a, entry 501)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-27T05:22:00Z'
updated_date: '2026-12-02T05:38:00Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1169000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert chose A on Q-428a (2026-11-27, entry 501, Sergeant D asked, not answered): the heating-failure warning must not count a tolerance-band pause; hours are then not flagged/dropped from the self-tune because of it (entry 358). satDiagEventsStep: bandOff restarts the window, no new flag in a pause, a set flag stays until the next full window.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test red on the old code (a band pause cooling is flagged as a failure) and green on the fix, same test file
- [ ] #2 Sergeant D's answer recorded before push (entry 501 is the maintainer's choice)
- [ ] #3 Not verified on a unit; check on the next capture with a band pause at maximum duty
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-27 (otgw-webui): code in lane ba-428a, local, NOT pushed. satDiagEventsStep: SatDiagIn.bandOff (the band holds CH off; not a PWM OFF phase, which would otherwise stop the warning at max PWM duty) restarts the window, no new flag in a pause, a flag already set stays until the next full window. Test: tests/test_sat_diag_events.py red on old (hf_band flagged a failure at tick 30 from the band-pause cooling), green 16/16; test_sat_ch_enable_band_required 4, test_sat_cold_cut_min_burn 8. Risk: a real failure that starts inside a band pause is flagged 15 min after CH is asked again. Entries 358 and 501. Push only after Sergeant D answers or Robert says go.

2026-11-27 reading of entry 501 (ours, to be confirmed by Sergeant D): 'silent in a band pause' is implemented as: restart on SatDiagIn.bandOff (= _sat_tolBandOff). A PWM OFF phase is NOT a band pause and keeps counting. Reason: chAsked is also false in every PWM OFF phase; restarting there would stop the warning at maximum PWM duty (OFF phase every 15-20 min, window 15 min). Tests (tests/test_sat_diag_events.py, DiagEvents): test_a_band_pause_cooling_is_not_a_heating_failure_q428a (red on old: false failure at tick 30), test_a_flagged_failure_stays_through_a_band_pause_q428a; existing heating-failure tests unchanged. Alternative put to Sergeant D: restart also in a PWM OFF phase.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed on a waiver by Robert, CLI, 2026-12-02 06:28-06:31 (interactive answer, relayed by the coordinator; not seen by otgw-docs). Code d125b8c58 and bbed4bcb8 (ancestors of origin/dev, checked 2026-12-02). AC1: python -m pytest tests/test_sat_diag_events.py -q gives 16 passed; red on the old code (a band pause cooling flagged as a heating failure at tick 30) was recorded 2026-11-27 and not repeated here. AC2 (as relayed: covered by entry 501, the maintainer's choice): entry 501 records Robert's choice A, 2026-11-27 04:58:51 UTC (the heating-failure window counts only while SAT has CH enabled; silent inside a band pause). Sergeant D was asked (Q-428a) and the register holds no answer from him (only entry 501 mentions Q-428a), so AC2 as worded, his answer recorded, is NOT met; it is closed on the maintainer's choice. AC3 WAIVER (as relayed): 'not verified on a unit'; the next capture with a band pause at maximum duty is the check. Reading of entry 501 (ours, not confirmed by Sergeant D): silent in a band pause means restart on the band-off state; a PWM OFF phase is not a band pause and keeps counting; a flag already set stays until the next full window. Risk named in the notes: a real failure that starts inside a band pause is flagged 15 minutes after CH is asked again.
<!-- SECTION:FINAL_SUMMARY:END -->
